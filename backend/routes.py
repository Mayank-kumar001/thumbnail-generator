import json
import os
import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlmodel import Session, select

from database import get_session
from models import Job, Thumbnail

from services.generator_service import generate_single_thumbnail, STYLE_ORDER, process_job
from services.imagekit_service import upload_file, get_variants

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

#request-response schema

class CreateJobRequest(BaseModel):
    prompt: str
    headshot_url: str
    num_thumbnails: int 

class CreateJobResponse(BaseModel):
    job_id: str

class ThumbnailResponse(BaseModel):
    thumbnail_id: str
    style_name: str
    status: str
    imagekit_url: str | None = None
    error_message: str | None = None
    variants: dict | None = None

class JobResponse(BaseModel):
    id: str
    prompt: str
    num_thumbnails: int
    headshot_url: str
    status: str
    thumbnails: list[ThumbnailResponse] 

@router.post("/upload-headshot")
async def upload_headshot(file: UploadFile = File(...)):
    content = await file.read()
    logger.info(f"Received headshot upload: {file.filename}, size: {len(content)} bytes")

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        upload_result = upload_file(
            content,
            file.filename or "headshot.png",
            "headshots",
            file.content_type or "image/png",
        )
        return {"url": upload_result}
    except Exception as e:
        logger.error(f"Error uploading headshot: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to upload headshot",
        ) from e

@router.post("/create-job", response_model=CreateJobResponse)
async def create_job(request: CreateJobRequest, session: Session = Depends(get_session)):
    # Validate the number of thumbnails requested
    if request.num_thumbnails < 1 or request.num_thumbnails > len(STYLE_ORDER):
        raise HTTPException(
            status_code=400,
            detail=f"num_thumbnails must be between 1 and {len(STYLE_ORDER)}",
        )

    # Create a new job entry in the database
    job = Job(prompt=request.prompt, headshot_url=request.headshot_url, num_thumbnails=request.num_thumbnails)
    session.add(job)
    styles = STYLE_ORDER[:request.num_thumbnails]
    for style in styles:
        thumbnail = Thumbnail(job_id=job.id, style_name=style)
        session.add(thumbnail)
    session.commit()

    # fire and forget style of generation
    asyncio.create_task(process_job(job.id))

    return CreateJobResponse(job_id=job.id)


@router.get("/job/{job_id}", response_model=JobResponse)
def get_job(job_id: str, session: Session = Depends(get_session)):
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    thumbnails_response = []
    for thumbnail in job.thumbnails:
        imagekit_url = thumbnail.url if thumbnail.status == "uploaded" else None
        variants = get_variants(thumbnail.url) if thumbnail.status == "uploaded" else None
        thumbnails_response.append(
            ThumbnailResponse(
                thumbnail_id=thumbnail.id,
                style_name=thumbnail.style_name,
                status=thumbnail.status,
                imagekit_url=imagekit_url,
                error_message=thumbnail.error_message,
                variants=variants,
            )
        )

    return JobResponse(
        id=job.id,
        prompt=job.prompt,
        num_thumbnails=job.num_thumbnails,
        headshot_url=job.headshot_url,
        status=job.status,
        thumbnails=thumbnails_response,
    )

@router.get("/jobs/{job_id}/stream")
async def sream_job(job_id:str):
    async def event_generator():
        from database import engine
        sent_thumbnails = set()

        while True:
            with Session(engine) as session:
                job = session.get(Job, job_id)
                if not job:
                    yield f"event: job_error\ndata: {json.dumps({'error': 'Job not found'})}\n\n"
                    break

                for thumbnail in job.thumbnails:
                    if thumbnail.id not in sent_thumbnails:
                        if thumbnail.status == "uploaded":
                            variants = get_variants(thumbnail.url)
                            data = json.dumps({
                                "thumbnail_id": thumbnail.id,
                                "style_name": thumbnail.style_name,
                                "status": thumbnail.status,
                                "imagekit_url": thumbnail.url,
                                "variants": variants,
                            })
                            yield f"event: thumbnail_ready\ndata: {data}\n\n"
                            sent_thumbnails.add(thumbnail.id)
                        elif thumbnail.status.lower() == "failed":
                            data = json.dumps({
                                "thumbnail_id": thumbnail.id,
                                "style_name": thumbnail.style_name,
                                "status": thumbnail.status,
                                "error_message": thumbnail.error_message,
                            })
                            yield f"event: thumbnail_failed\ndata: {data}\n\n"
                            sent_thumbnails.add(thumbnail.id)
                all_done = all(
                    thumbnail.status.lower() in {"uploaded", "failed"}
                    for thumbnail in job.thumbnails
                )
                if all_done and len(sent_thumbnails) == len(job.thumbnails):
                    data = json.dumps({"job_id": job.id, "status": job.status})
                    yield f"event: job_completed\ndata: {data}\n\n"
                    return

            await asyncio.sleep(1.5)

    return StreamingResponse(
        event_generator(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache", 
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
            }
        )