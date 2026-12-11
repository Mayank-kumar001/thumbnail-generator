import { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import {
  createJob,
  subscribeToJobUpdates,
  uploadHeadshot,
} from "./api";

function App() {
  const [selectedImage, setSelectedImage] = useState(null);
  const [description, setDescription] = useState("");
  const [numThumbnails, setNumThumbnails] = useState(1);
  const [thumbnails, setThumbnails] = useState([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const eventSourceRef = useRef(null);

  useEffect(() => {
    return () => eventSourceRef.current?.close();
  }, []);

  const updateThumbnail = (thumbnail) => {
    setThumbnails((current) => [
      ...current.filter(
        (item) => item.thumbnail_id !== thumbnail.thumbnail_id,
      ),
      thumbnail,
    ]);
  };

  const handle_generate = async () => {
    if (!selectedImage) {
      toast.error("Select an image.");
      return;
    }

    if (description.trim().length < 10) {
      toast.error("Description must be at least 10 characters long.");
      return;
    }

    eventSourceRef.current?.close();
    setThumbnails([]);
    setIsGenerating(true);

    try {
      const { url } = await uploadHeadshot(selectedImage);
      const { job_id: jobId } = await createJob(
        description.trim(),
        numThumbnails,
        url,
      );

      eventSourceRef.current = subscribeToJobUpdates(
        jobId,
        updateThumbnail,
        (job) => {
          setIsGenerating(false);
          eventSourceRef.current?.close();
          if (job.status === "FAILED") {
            toast.error("Thumbnail generation failed.");
          } else {
            toast.success("Thumbnail generation completed.");
          }
        },
        (thumbnail) => {
          updateThumbnail(thumbnail);
          toast.error(
            thumbnail.error_message || "Failed to generate a thumbnail.",
          );
        },
        (error) => {
          setIsGenerating(false);
          toast.error(error.message);
        },
      );
    } catch (error) {
      setIsGenerating(false);
      toast.error(
        error instanceof Error ? error.message : "Failed to start generation.",
      );
    }
  };

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-14 text-slate-900 sm:px-6">
      <div className="mx-auto max-w-5xl">
        <header className="text-center">
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            Thumbnail Generator
          </h1>
          <p className="mt-3 text-lg text-slate-500">
            Generate Your Thumbnails Here
          </p>
        </header>

        <section className="mt-10 rounded-3xl border border-slate-200 bg-white p-3 shadow-xl shadow-slate-200/60 sm:p-5">
          <div className="grid gap-5 md:grid-cols-2">
            <label className="relative block cursor-pointer rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 p-3 ring-4 ring-white ring-offset-2 ring-offset-slate-100 transition hover:border-violet-400 hover:bg-violet-50/40">
              <input
                className="peer sr-only"
                type="file"
                accept="image/*"
                onChange={(event) =>
                  setSelectedImage(event.target.files?.[0] ?? null)
                }
              />
              <div className="flex min-h-72 flex-col items-center justify-center rounded-xl px-5 text-center peer-focus-visible:ring-2 peer-focus-visible:ring-violet-500">
                <span className="mb-4 flex size-14 items-center justify-center rounded-full bg-violet-100 text-3xl font-light text-violet-700">
                  +
                </span>
                <span className="font-semibold">
                  {selectedImage ? "Image selected" : "Upload your image"}
                </span>
                <span className="mt-2 text-sm text-slate-500">
                  {selectedImage
                    ? selectedImage.name
                    : "Click to browse for an image"}
                </span>
              </div>
            </label>

            <div className="flex flex-col p-3 sm:p-5">
              <label
                htmlFor="description"
                className="mb-2 text-sm font-semibold text-slate-700"
              >
                Describe your thumbnail
              </label>
              <textarea
                onChange={(e) => setDescription(e.target.value)}
                id="description"
                placeholder="Tell us what you want your thumbnail to look like..."
                className="min-h-52 flex-1 resize-y rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm outline-none transition placeholder:text-slate-400 focus:border-violet-400 focus:ring-4 focus:ring-violet-100"
              />
              <div className="mt-5">
                <div className="mb-2 flex items-center justify-between">
                  <label
                    htmlFor="num-thumbnails"
                    className="text-sm font-semibold text-slate-700"
                  >
                    Number of images
                  </label>
                  <span className="text-sm text-slate-600">
                    {numThumbnails}
                  </span>
                </div>
                <input
                  id="num-thumbnails"
                  type="range"
                  min={1}
                  max={3}
                  step={1}
                  value={numThumbnails}
                  onChange={(event) =>
                    setNumThumbnails(Number(event.target.value))
                  }
                  className="w-full accent-violet-600"
                />
                <div className="flex justify-between text-xs text-slate-500">
                  <span>1</span>
                  <span>3</span>
                </div>
              </div>
              <button
                type="button"
                onClick={handle_generate}
                disabled={isGenerating}
                className="mt-5 rounded-xl bg-violet-600 px-5 py-3.5 font-semibold text-white transition hover:bg-violet-700 focus:outline-none focus:ring-4 focus:ring-violet-200"
              >
                {isGenerating ? "Generating..." : "Generate Thumbnail"}
              </button>
            </div>
          </div>
        </section>

        {(isGenerating || thumbnails.length > 0) && (
          <section className="mt-8 rounded-3xl border border-slate-200 bg-white p-5 shadow-lg shadow-slate-200/50">
            <h2 className="text-xl font-semibold">Your thumbnails</h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {thumbnails.map((thumbnail) => (
                <article
                  key={thumbnail.thumbnail_id}
                  className="overflow-hidden rounded-xl border border-slate-200"
                >
                  {thumbnail.imagekit_url ? (
                    <img
                      src={thumbnail.imagekit_url}
                      alt={`${thumbnail.style_name} thumbnail`}
                      className="aspect-video w-full object-cover"
                    />
                  ) : (
                    <div className="flex aspect-video items-center justify-center bg-slate-50 p-4 text-center text-sm text-slate-500">
                      {thumbnail.error_message || "Generating thumbnail..."}
                    </div>
                  )}
                  <p className="p-3 text-sm font-medium">
                    {thumbnail.style_name.replaceAll("_", " ")}
                  </p>
                </article>
              ))}
            </div>
          </section>
        )}
      </div>
    </main>
  );
}

export default App;
