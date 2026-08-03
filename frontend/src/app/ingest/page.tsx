"use client";

import { useState, useRef } from "react";
import { Upload, CheckCircle, AlertCircle, FileText } from "lucide-react";

type Format = "csv" | "cim-xml";

interface UploadResult {
  success: boolean;
  job_id?: string;
  records_parsed?: number;
  message?: string;
  error?: string;
}

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
const TENANT_ID =
  process.env.NEXT_PUBLIC_TENANT_ID ||
  "00000000-0000-0000-0000-000000000001";

export default function IngestPage() {
  const [format, setFormat] = useState<Format>("csv");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<UploadResult | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const endpoint = format === "csv" ? "/ingest/csv" : "/ingest/cim-xml";
  const accept = format === "csv" ? ".csv" : ".xml";

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    setFile(f);
    setResult(null);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0] ?? null;
    if (f) {
      setFile(f);
      setResult(null);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setResult(null);
    try {
      const body = new FormData();
      body.append("file", file);
      const url = new URL(`${API_BASE}${endpoint}`);
      url.searchParams.set("tenant_id", TENANT_ID);
      const res = await fetch(url.toString(), { method: "POST", body });
      const data = await res.json();
      if (!res.ok) {
        setResult({ success: false, error: data?.detail ?? `Error ${res.status}` });
      } else {
        setResult({ success: true, ...data });
      }
    } catch (err) {
      setResult({ success: false, error: String(err) });
    } finally {
      setUploading(false);
    }
  };

  const reset = () => {
    setFile(null);
    setResult(null);
    if (fileRef.current) fileRef.current.value = "";
  };

  return (
    <div className="p-6 space-y-6 max-w-2xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Upload Data</h1>
        <p className="text-sm text-slate-500 mt-1">
          Ingest meter readings via CSV or CIM-XML files
        </p>
      </div>

      {/* Format Selector */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <div>
          <label className="text-sm font-semibold text-slate-700 block mb-2">
            File Format
          </label>
          <div className="flex gap-3">
            {(["csv", "cim-xml"] as Format[]).map((f) => (
              <button
                key={f}
                onClick={() => {
                  setFormat(f);
                  reset();
                }}
                className={`flex-1 py-2.5 px-4 rounded-lg border text-sm font-medium transition-colors ${
                  format === f
                    ? "border-indigo-600 bg-indigo-50 text-indigo-700"
                    : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
                }`}
              >
                {f === "csv" ? "CSV (Meter Readings)" : "CIM-XML (Network Model)"}
              </button>
            ))}
          </div>
        </div>

        {/* Drop Zone */}
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={handleDrop}
          onClick={() => fileRef.current?.click()}
          className={`relative rounded-xl border-2 border-dashed p-10 flex flex-col items-center justify-center gap-3 cursor-pointer transition-colors ${
            file
              ? "border-indigo-400 bg-indigo-50"
              : "border-slate-300 hover:border-indigo-400 hover:bg-slate-50"
          }`}
        >
          <input
            ref={fileRef}
            type="file"
            accept={accept}
            onChange={handleFileChange}
            className="hidden"
          />
          {file ? (
            <>
              <FileText size={32} className="text-indigo-500" />
              <div className="text-center">
                <p className="font-semibold text-slate-800">{file.name}</p>
                <p className="text-xs text-slate-400 mt-0.5">
                  {(file.size / 1024).toFixed(1)} KB
                </p>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  reset();
                }}
                className="text-xs text-red-500 hover:underline"
              >
                Remove
              </button>
            </>
          ) : (
            <>
              <Upload size={32} className="text-slate-400" />
              <div className="text-center">
                <p className="font-medium text-slate-600">
                  Drop your {format.toUpperCase()} file here
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  or click to browse — accepts {accept} files
                </p>
              </div>
            </>
          )}
        </div>

        {/* Upload Button */}
        <button
          onClick={handleUpload}
          disabled={!file || uploading}
          className={`w-full py-3 rounded-lg text-sm font-semibold transition-colors ${
            !file || uploading
              ? "bg-slate-100 text-slate-400 cursor-not-allowed"
              : "bg-indigo-600 text-white hover:bg-indigo-700"
          }`}
        >
          {uploading ? "Uploading…" : "Upload File"}
        </button>
      </div>

      {/* Result */}
      {result && (
        <div
          className={`rounded-xl border p-5 flex gap-4 ${
            result.success
              ? "bg-green-50 border-green-200"
              : "bg-red-50 border-red-200"
          }`}
        >
          <div className="shrink-0">
            {result.success ? (
              <CheckCircle size={22} className="text-green-600" />
            ) : (
              <AlertCircle size={22} className="text-red-600" />
            )}
          </div>
          <div className="space-y-1">
            <p
              className={`font-semibold text-sm ${
                result.success ? "text-green-800" : "text-red-800"
              }`}
            >
              {result.success ? "Upload Successful" : "Upload Failed"}
            </p>
            {result.success && (
              <>
                {result.records_parsed != null && (
                  <p className="text-sm text-green-700">
                    Records parsed:{" "}
                    <span className="font-bold">{result.records_parsed}</span>
                  </p>
                )}
                {result.job_id && (
                  <p className="text-xs text-green-600">
                    Job ID: <code className="font-mono">{result.job_id}</code>
                  </p>
                )}
                {result.message && (
                  <p className="text-xs text-green-600">{result.message}</p>
                )}
              </>
            )}
            {!result.success && result.error && (
              <p className="text-sm text-red-700">{result.error}</p>
            )}
          </div>
        </div>
      )}

      {/* Format Notes */}
      <div className="rounded-xl border border-slate-200 bg-slate-50 p-5 space-y-3">
        <h3 className="text-sm font-semibold text-slate-700">Format Notes</h3>
        <div className="space-y-2 text-xs text-slate-500">
          <p>
            <span className="font-semibold text-slate-600">CSV:</span> Upload
            meter reading data with columns for meter ID, timestamp, energy
            values. Used for bulk reading ingestion.
          </p>
          <p>
            <span className="font-semibold text-slate-600">CIM-XML:</span>{" "}
            Upload IEC CIM-compliant XML files describing the network topology
            (feeders, transformers, meters).
          </p>
        </div>
      </div>
    </div>
  );
}
