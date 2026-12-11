const BASE_URL = "/api";

export async function uploadHeadshot(file) {
    const formData = new FormData();
    formData.append("file", file);

    const response = await fetch(`${BASE_URL}/upload-headshot`, {
        method: "POST",
        body: formData,
    });
    if (!response.ok) {
        throw new Error("Failed to upload headshot");
    }
    return response.json();
}

export async function createJob(prompt, numThumbnails, headshotUrl) {
    const response = await fetch(`${BASE_URL}/create-job`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            prompt,
            num_thumbnails: numThumbnails,
            headshot_url: headshotUrl,
        }),
    });
    if (!response.ok) {
        throw new Error("Failed to create job");
    }
    return response.json();
}

export function subscribeToJobUpdates(
    jobId,
    onThumbnailReady,
    onJobCompleted,
    onThumbnailFailed,
    onError,
) {
    const eventSource = new EventSource(
        `${BASE_URL}/jobs/${encodeURIComponent(jobId)}/stream`,
    );
    let hasReportedError = false;

    const reportError = (error) => {
        if (hasReportedError) return;
        hasReportedError = true;
        onError(error);
        eventSource.close();
    };

    eventSource.addEventListener("thumbnail_ready", (event) => {
        onThumbnailReady(JSON.parse(event.data));
    });

    eventSource.addEventListener("job_completed", (event) => {
        onJobCompleted(JSON.parse(event.data));
    });

    eventSource.addEventListener("thumbnail_failed", (event) => {
        onThumbnailFailed(JSON.parse(event.data));
    });

    eventSource.addEventListener("job_error", (event) => {
        const { error } = JSON.parse(event.data);
        reportError(new Error(error));
    });

    eventSource.addEventListener("error", () => {
        if (eventSource.readyState === EventSource.CLOSED) {
            reportError(new Error("Connection to job updates closed."));
        }
    });

    return eventSource;
}
