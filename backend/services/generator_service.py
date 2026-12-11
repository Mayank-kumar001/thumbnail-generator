import asyncio
import logging

from sqlmodel import Session, select
from database import engine
from models import Thumbnail, Job
from services.cloudflare_service import generate_thumbnail
from services.imagekit_service import upload_file

logger = logging.getLogger(__name__)

STYLES = {
    "bold_dramatic": (
        "Create a bold, dramatic YouTube thumbnail with high contrast, "
        "cinematic lighting, dark moody background, and powerful composition. "
        "The person's face should be prominent with a dramatic expression."
    ),
    "clean_minimal": (
        "Create a clean, minimal YouTube thumbnail with bright lighting, "
        "white/light background, modern professional aesthetic, plenty of "
        "whitespace, and sharp clean composition. The person should look "
        "approachable and professional."
    ),
    "vibrant_energetic": (
        "Create a vibrant, energetic YouTube thumbnail with colorful gradients, "
        "dynamic angles, eye-catching pop-art style colors, and energetic "
        "composition. The person should have an excited or engaging "
        "expression."
    ),
}

STYLE_ORDER = ["bold_dramatic", "clean_minimal", "vibrant_energetic"]

async def generate_single_thumbnail(thumbnail_id:str, prompt:str, headshot_url: str):
    #db-> status-generating
    with Session(engine) as session:
        thumb = session.get(Thumbnail, thumbnail_id)
        thumb.status = "Generating"
        style_name = thumb.style_name
        session.add(thumb)
        session.commit()
    # AI call
    try:
        style_prompt = STYLES.get(style_name, STYLES["bold_dramatic"])
        image_bytes = await asyncio.to_thread(
            generate_thumbnail,
            prompt,
            style_prompt,
            headshot_url,
        )

        with Session(engine) as session:
            thumb = session.get(Thumbnail, thumbnail_id)
            if thumb is None:
                logger.error("Thumbnail %s was not found.", thumbnail_id)
                return

            job_id = thumb.job_id

        url = await asyncio.to_thread(
            upload_file,
            file_bytes=image_bytes,
            file_name=f"{thumbnail_id}.png",
            folder=f"thumbnails/{job_id}/",
        )

        with Session(engine) as session:
            thumb = session.get(Thumbnail, thumbnail_id)
            if thumb is not None:
                thumb.status = "uploaded"
                thumb.url = url
                thumb.error_message = None
                session.add(thumb)
                session.commit()
    except Exception as e:
        logger.exception("Failed to process thumbnail %s", thumbnail_id)
        with Session(engine) as session:
            thumb = session.get(Thumbnail, thumbnail_id)
            if thumb is not None:
                thumb.status = "failed"
                thumb.error_message = str(e)[:500]
                session.add(thumb)
                session.commit()


async def process_job(job_id: str):
# make job as processing
    with Session(engine) as session:
        job = session.get(Job, job_id)
        job.status = "PROCESSING"
        prompt = job.prompt
        headshot_url = job.headshot_url
        thumbnails = job.thumbnails
        thumbnail_ids = [thumbnail.id for thumbnail in job.thumbnails]
        session.add(job)
        session.commit()

    tasks = [
    generate_single_thumbnail(tid, prompt, headshot_url)
    for tid in thumbnail_ids
]
    await asyncio.gather(*tasks, return_exceptions=True)

    with Session(engine) as session:
        thumbnails = session.exec(
        select(Thumbnail).where(Thumbnail.job_id == job_id)
        ).all()
        all_failed = all(t.status == "failed" for t in thumbnails)
        job = session.get(Job, job_id)
        job.status = "FAILED" if all_failed else "COMPLETED"
        session.add(job)
        session.commit()



#find all thumbnails for this job
# start one worker for each thumbnail
# wait for all worker to finish
# mark job as completed/failed

