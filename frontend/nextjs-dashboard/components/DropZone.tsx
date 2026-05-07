"use client";

import { useCallback, useState } from "react";

const ALLOWED_TYPES = new Set([
  "application/pdf",
  "image/png",
  "image/jpeg",
  "image/tiff",
  "image/bmp",
  "image/webp",
]);

interface Props {
  onFile: (file: File) => void;
  uploading: boolean;
}

export default function DropZone({ onFile, uploading }: Props) {
  const [dragging, setDragging] = useState(false);
  const [typeError, setTypeError] = useState<string | null>(null);

  const validate = (file: File): boolean => {
    if (!ALLOWED_TYPES.has(file.type)) {
      setTypeError(`Unsupported type "${file.type || "unknown"}". Please upload a PDF or image.`);
      return false;
    }
    setTypeError(null);
    return true;
  };

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      const file = e.dataTransfer.files[0];
      if (file && validate(file)) onFile(file);
    },
    [onFile]
  );

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && validate(file)) onFile(file);
    e.target.value = "";
  };

  return (
    <div>
      <label
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center gap-3 border-2 border-dashed rounded-xl p-10 cursor-pointer transition-colors
          ${dragging ? "border-indigo-400 bg-indigo-950" : "border-border hover:border-slate-500"}
          ${uploading ? "opacity-60 pointer-events-none" : ""}`}
      >
        <div className="text-4xl">📄</div>
        <div className="text-center">
          <p className="text-slate-200 font-medium">
            {uploading ? "Uploading…" : "Drop a PDF or image here"}
          </p>
          <p className="text-slate-400 text-sm mt-1">or click to browse</p>
          <p className="text-slate-500 text-xs mt-2">PDF, PNG, JPG, TIFF, BMP, WEBP supported</p>
        </div>
        <input
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,.tiff,.bmp,.webp"
          className="hidden"
          onChange={handleChange}
          disabled={uploading}
        />
      </label>
      {typeError && (
        <p className="mt-2 text-red-400 text-sm">{typeError}</p>
      )}
    </div>
  );
}
