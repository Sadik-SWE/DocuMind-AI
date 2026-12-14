
"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity, FileText, UploadCloud, Search, RefreshCw,
  CheckCircle2, AlertCircle, Clock, XCircle, Eye,
  Database, ShieldCheck, BrainCircuit, LoaderCircle,
  Save, X
} from "lucide-react";

const API = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000"
) + "/api/v1";

function formatDate(value) {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

function statusStyle(status) {
  const styles = {
    completed: "bg-emerald-50 text-emerald-700",
    needs_review: "bg-amber-50 text-amber-700",
    queued: "bg-blue-50 text-blue-700",
    processing: "bg-violet-50 text-violet-700",
    failed: "bg-red-50 text-red-700",
  };
  return styles[status] || "bg-slate-100 text-slate-600";
}

function StatusIcon({ status }) {
  if (status === "completed") return <CheckCircle2 size={15} />;
  if (status === "failed") return <XCircle size={15} />;
  if (status === "processing") return <LoaderCircle size={15} className="animate-spin" />;
  if (status === "needs_review") return <AlertCircle size={15} />;
  return <Clock size={15} />;
}

function getPrimaryInvoice(document) {
  return (
    document?.extracted_data?.invoice ||
    document?.extracted_data?.invoices?.[0] ||
    {}
  );
}

export default function Home() {
  const [documents, setDocuments] = useState([]);
  const [selected, setSelected] = useState(null);
  const [history, setHistory] = useState([]);
  const [search, setSearch] = useState("");
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);

  // Manual correction states
  const [correction, setCorrection] = useState({});
  const [savingCorrection, setSavingCorrection] = useState(false);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const response = await fetch(`${API}/documents/?page=1&limit=100`);
      if (!response.ok) throw new Error("Could not load documents.");

      const data = await response.json();
      setDocuments(data.documents || []);
    } catch (err) {
      setError(err.message || "Backend connection failed.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  async function searchDocuments(e) {
    e?.preventDefault();

    if (!search.trim()) return loadDocuments();

    setLoading(true);
    setError("");

    try {
      const response = await fetch(
        `${API}/documents/search?q=${encodeURIComponent(search)}&page=1&limit=100`
      );

      if (!response.ok) throw new Error("Search failed.");

      const data = await response.json();
      setDocuments(data.documents || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function uploadDocuments() {
    if (!files.length) {
      setError("Please select at least one document.");
      return;
    }

    setUploading(true);
    setError("");
    setMessage("");

    try {
      const formData = new FormData();
      files.forEach((file) => formData.append("files", file));

      const response = await fetch(`${API}/documents/upload`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Upload failed.");
      }

      const successful = data.queued || 0;
      setMessage(`${successful} document(s) queued successfully.`);
      setFiles([]);

      const input = document.getElementById("file-upload");
      if (input) input.value = "";

      await loadDocuments();
    } catch (err) {
      setError(err.message || "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function viewDocument(id) {
    setError("");
    setMessage("");

    try {
      const [docResponse, historyResponse] = await Promise.all([
        fetch(`${API}/documents/${id}`),
        fetch(`${API}/documents/${id}/history`),
      ]);

      if (!docResponse.ok) throw new Error("Document not found.");

      const doc = await docResponse.json();

      const historyData = historyResponse.ok
        ? await historyResponse.json()
        : { history: [] };

      setSelected(doc);
      setHistory(historyData.history || []);

      // Initialize editable invoice data
      const invoice = getPrimaryInvoice(doc);

      setCorrection({
        invoice_number: invoice.invoice_number ?? "",
        invoice_date: invoice.invoice_date ?? "",
        supplier_name: invoice.supplier_name ?? "",
        customer_name: invoice.customer_name ?? "",
        subtotal: invoice.subtotal ?? "",
        tax: invoice.tax ?? "",
        total: invoice.total ?? "",
        currency: invoice.currency ?? "",
        line_items: invoice.line_items || [],
      });
    } catch (err) {
      setError(err.message);
    }
  }

  function updateCorrection(field, value) {
    setCorrection((previous) => ({
      ...previous,
      [field]: value,
    }));
  }

  async function saveCorrection(e) {
    e.preventDefault();

    if (!selected) return;

    setSavingCorrection(true);
    setError("");
    setMessage("");

    try {
      const payload = {
        ...correction,
        subtotal:
          correction.subtotal === "" || correction.subtotal == null
            ? null
            : Number(correction.subtotal),

        tax:
          correction.tax === "" || correction.tax == null
            ? null
            : Number(correction.tax),

        total:
          correction.total === "" || correction.total == null
            ? null
            : Number(correction.total),

        line_items: correction.line_items || [],
      };

      const response = await fetch(
        `${API}/documents/${selected.id}/correct`,
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Could not save invoice correction."
        );
      }

      setMessage("Invoice corrected and revalidated successfully.");

      // Reload latest document and validation history
      await viewDocument(selected.id);
      await loadDocuments();

    } catch (err) {
      setError(err.message || "Correction failed.");
    } finally {
      setSavingCorrection(false);
    }
  }

  async function reprocess(id) {
    setError("");
    setMessage("");

    try {
      const response = await fetch(`${API}/documents/${id}/reprocess`, {
        method: "POST",
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Reprocessing failed.");
      }

      setMessage("Document queued for reprocessing.");
      await viewDocument(id);
      await loadDocuments();

    } catch (err) {
      setError(err.message);
    }
  }

  const completed = documents.filter(
    (d) => d.status === "completed"
  ).length;

  const review = documents.filter(
    (d) => d.status === "needs_review"
  ).length;

  const processing = documents.filter(
    (d) => ["queued", "processing"].includes(d.status)
  ).length;

  return (
    <main className="min-h-screen bg-[#f7f8fc] text-slate-800">

      {/* Sidebar */}
      <aside className="fixed left-0 top-0 z-20 hidden h-screen w-64 flex-col border-r border-slate-200 bg-white p-6 lg:flex">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-indigo-600 p-2.5 text-white">
            <BrainCircuit size={24} />
          </div>

          <div>
            <h1 className="text-xl font-bold">DocuMind AI</h1>
            <p className="text-xs text-slate-400">Document Intelligence</p>
          </div>
        </div>

        <div className="mt-12 space-y-2">
          <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-slate-400">
            Workspace
          </p>

          <a href="#" className="flex items-center gap-3 rounded-xl bg-indigo-50 px-4 py-3 font-semibold text-indigo-700">
            <Activity size={19} /> Dashboard
          </a>

          <a href="#documents" className="flex items-center gap-3 rounded-xl px-4 py-3 text-slate-600 hover:bg-slate-50">
            <FileText size={19} /> Documents
          </a>

          <a href="#upload" className="flex items-center gap-3 rounded-xl px-4 py-3 text-slate-600 hover:bg-slate-50">
            <UploadCloud size={19} /> Upload Files
          </a>
        </div>

        <div className="mt-auto rounded-2xl bg-slate-50 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <ShieldCheck size={18} className="text-emerald-600" />
            Secure Workspace
          </div>

          <p className="mt-2 text-xs leading-5 text-slate-500">
            Financial document processing and validation.
          </p>
        </div>
      </aside>

      {/* Main content */}
      <section className="lg:ml-64">

        <header className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white/90 px-5 py-4 backdrop-blur md:px-9">
          <div>
            <p className="text-xs text-slate-400">Workspace / Overview</p>
            <h2 className="text-xl font-bold">Dashboard</h2>
          </div>

          <button
            onClick={loadDocuments}
            className="flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium hover:bg-slate-50"
          >
            <RefreshCw size={16} /> Refresh
          </button>
        </header>

        <div className="space-y-7 p-5 md:p-9">

          <div>
            <h2 className="text-2xl font-bold tracking-tight">
              Welcome to DocuMind AI
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              Intelligent financial document processing and invoice extraction.
            </p>
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {error}
            </div>
          )}

          {message && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">
              {message}
            </div>
          )}

          {/* Statistics */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                label: "Total Documents",
                value: documents.length,
                icon: FileText,
                color: "text-indigo-600",
                bg: "bg-indigo-50",
              },
              {
                label: "Completed",
                value: completed,
                icon: CheckCircle2,
                color: "text-emerald-600",
                bg: "bg-emerald-50",
              },
              {
                label: "Needs Review",
                value: review,
                icon: AlertCircle,
                color: "text-amber-600",
                bg: "bg-amber-50",
              },
              {
                label: "Processing",
                value: processing,
                icon: Clock,
                color: "text-violet-600",
                bg: "bg-violet-50",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm text-slate-500">
                    {item.label}
                  </span>

                  <div className={`rounded-xl p-2.5 ${item.bg} ${item.color}`}>
                    <item.icon size={20} />
                  </div>
                </div>

                <p className="mt-4 text-3xl font-bold">{item.value}</p>
              </div>
            ))}
          </div>

          {/* Upload */}
          <section
            id="upload"
            className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <div className="mb-5">
              <h3 className="text-lg font-bold">Upload Documents</h3>

              <p className="mt-1 text-sm text-slate-500">
                Upload invoices and financial documents for AI processing.
              </p>
            </div>

            <label
              htmlFor="file-upload"
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                setFiles(Array.from(e.dataTransfer.files));
              }}
              className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-9 text-center transition ${
                dragging
                  ? "border-indigo-500 bg-indigo-50"
                  : "border-slate-300 bg-slate-50 hover:border-indigo-400"
              }`}
            >
              <div className="rounded-2xl bg-indigo-100 p-4 text-indigo-600">
                <UploadCloud size={30} />
              </div>

              <p className="mt-4 font-semibold">
                Click to browse or drag and drop
              </p>

              <p className="mt-2 text-xs text-slate-500">
                PDF, JPG, PNG, TIFF, XLSX, XLS, CSV · Maximum 50 MB per file
              </p>

              <input
                id="file-upload"
                type="file"
                multiple
                accept=".pdf,.jpg,.jpeg,.png,.tif,.tiff,.xlsx,.xls,.csv"
                className="hidden"
                onChange={(e) => setFiles(Array.from(e.target.files))}
              />
            </label>

            {files.length > 0 && (
              <div className="mt-4 space-y-2">
                {files.map((file, i) => (
                  <div
                    key={`${file.name}-${i}`}
                    className="flex justify-between rounded-lg bg-slate-50 p-3 text-sm"
                  >
                    <span>{file.name}</span>
                    <span className="text-slate-400">
                      {(file.size / 1024).toFixed(1)} KB
                    </span>
                  </div>
                ))}
              </div>
            )}

            <button
              onClick={uploadDocuments}
              disabled={uploading || !files.length}
              className="mt-5 flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
            >
              {uploading ? (
                <LoaderCircle className="animate-spin" size={18} />
              ) : (
                <UploadCloud size={18} />
              )}

              {uploading ? "Uploading..." : "Upload & Process"}
            </button>
          </section>

          {/* Documents table */}
          <section
            id="documents"
            className="rounded-2xl border border-slate-200 bg-white shadow-sm"
          >
            <div className="flex flex-col justify-between gap-4 border-b border-slate-100 p-6 md:flex-row md:items-center">
              <div>
                <h3 className="text-lg font-bold">Recent Documents</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Uploaded financial documents and processing results.
                </p>
              </div>

              <form onSubmit={searchDocuments} className="flex gap-2">
                <div className="flex items-center gap-2 rounded-xl border border-slate-200 px-3">
                  <Search size={17} className="text-slate-400" />

                  <input
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search documents..."
                    className="w-full py-2 text-sm outline-none md:w-48"
                  />
                </div>

                <button className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white">
                  Search
                </button>
              </form>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-4">Document</th>
                    <th className="px-6 py-4">Type</th>
                    <th className="px-6 py-4">Status</th>
                    <th className="px-6 py-4">Uploaded</th>
                    <th className="px-6 py-4">Action</th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-slate-100">
                  {documents.map((doc) => (
                    <tr key={doc.id} className="hover:bg-slate-50">
                      <td className="px-6 py-4 font-medium">
                        {doc.original_filename}
                      </td>

                      <td className="px-6 py-4 uppercase text-slate-500">
                        {doc.file_type}
                      </td>

                      <td className="px-6 py-4">
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${statusStyle(doc.status)}`}
                        >
                          <StatusIcon status={doc.status} />
                          {doc.status}
                        </span>
                      </td>

                      <td className="whitespace-nowrap px-6 py-4 text-slate-500">
                        {formatDate(doc.created_at)}
                      </td>

                      <td className="px-6 py-4">
                        <button
                          onClick={() => viewDocument(doc.id)}
                          className="flex items-center gap-1 font-semibold text-indigo-600 hover:text-indigo-800"
                        >
                          <Eye size={16} /> View
                        </button>
                      </td>
                    </tr>
                  ))}

                  {!documents.length && (
                    <tr>
                      <td
                        colSpan="5"
                        className="px-6 py-12 text-center text-slate-400"
                      >
                        {loading
                          ? "Loading documents..."
                          : "No documents found. Upload your first document."}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {/* Document details */}
          {selected && (
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-lg font-bold">
                    Document #{selected.id}
                  </h3>

                  <p className="text-sm text-slate-500">
                    {selected.original_filename}
                  </p>
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() => reprocess(selected.id)}
                    className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50"
                  >
                    <RefreshCw size={15} /> Reprocess
                  </button>

                  <button
                    onClick={() => setSelected(null)}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-sm"
                  >
                    <X size={15} />
                  </button>
                </div>
              </div>

              <div className="mt-5 grid gap-3 sm:grid-cols-3">
                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-xs text-slate-500">Processing Status</p>
                  <p className="mt-2 font-bold">{selected.status}</p>
                </div>

                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-xs text-slate-500">File Size</p>
                  <p className="mt-2 font-bold">
                    {(selected.file_size / 1024).toFixed(1)} KB
                  </p>
                </div>

                <div className="rounded-xl bg-slate-50 p-4">
                  <p className="text-xs text-slate-500">Duplicate</p>
                  <p className="mt-2 font-bold">
                    {selected.is_duplicate ? "Yes" : "No"}
                  </p>
                </div>
              </div>

              {/* Extracted data */}
              <h4 className="mb-3 mt-6 font-bold">
                Extracted Invoice Data
              </h4>

              <pre className="max-h-96 overflow-auto rounded-xl bg-slate-950 p-5 text-xs leading-6 text-emerald-300">
                {JSON.stringify(selected.extracted_data, null, 2) ||
                  "No extracted data yet."}
              </pre>

              {/* Manual correction */}
              <div className="mt-8 border-t border-slate-100 pt-6">
                <div className="mb-5">
                  <h4 className="text-lg font-bold">
                    Manual Invoice Correction
                  </h4>

                  <p className="mt-1 text-sm text-slate-500">
                    Review extracted invoice details, correct inaccurate values,
                    and save them for revalidation.
                  </p>
                </div>

                <form onSubmit={saveCorrection}>
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">

                    {[
                      {
                        key: "invoice_number",
                        label: "Invoice Number",
                        type: "text",
                      },
                      {
                        key: "invoice_date",
                        label: "Invoice Date",
                        type: "text",
                      },
                      {
                        key: "supplier_name",
                        label: "Supplier Name",
                        type: "text",
                      },
                      {
                        key: "customer_name",
                        label: "Customer Name",
                        type: "text",
                      },
                      {
                        key: "subtotal",
                        label: "Subtotal",
                        type: "number",
                      },
                      {
                        key: "tax",
                        label: "Tax",
                        type: "number",
                      },
                      {
                        key: "total",
                        label: "Total",
                        type: "number",
                      },
                      {
                        key: "currency",
                        label: "Currency",
                        type: "text",
                      },
                    ].map((field) => (
                      <label key={field.key} className="block">
                        <span className="mb-2 block text-xs font-semibold text-slate-600">
                          {field.label}
                        </span>

                        <input
                          type={field.type}
                          step={
                            field.type === "number" ? "0.01" : undefined
                          }
                          value={correction[field.key] ?? ""}
                          onChange={(e) =>
                            updateCorrection(field.key, e.target.value)
                          }
                          className="w-full rounded-xl border border-slate-200 bg-white px-3 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                          placeholder={`Enter ${field.label.toLowerCase()}`}
                        />
                      </label>
                    ))}
                  </div>

                  <div className="mt-5 flex flex-wrap items-center gap-3">
                    <button
                      type="submit"
                      disabled={savingCorrection}
                      className="flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {savingCorrection ? (
                        <LoaderCircle size={17} className="animate-spin" />
                      ) : (
                        <Save size={17} />
                      )}

                      {savingCorrection
                        ? "Saving..."
                        : "Save & Revalidate"}
                    </button>

                    <span className="text-xs text-slate-500">
                      Changes will be validated and saved to the database.
                    </span>
                  </div>
                </form>
              </div>

              {/* Validation errors */}
              <h4 className="mb-3 mt-8 font-bold">Validation Errors</h4>

              {selected.validation_errors?.length ? (
                <div className="space-y-2">
                  {selected.validation_errors.map((item, index) => (
                    <div
                      key={index}
                      className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800"
                    >
                      {typeof item === "string"
                        ? item
                        : item.message || JSON.stringify(item)}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-emerald-600">
                  No validation errors found.
                </p>
              )}

              {/* Processing history */}
              <h4 className="mb-3 mt-6 font-bold">Processing History</h4>

              <div className="space-y-3">
                {history.map((item) => (
                  <div
                    key={item.id}
                    className="flex gap-3 border-l-2 border-indigo-200 pl-4"
                  >
                    <Database size={17} className="mt-1 text-indigo-500" />

                    <div>
                      <p className="text-sm font-semibold">
                        {item.action} · {item.status}
                      </p>

                      <p className="text-sm text-slate-500">
                        {item.message}
                      </p>

                      <p className="mt-1 text-xs text-slate-400">
                        {formatDate(item.created_at)}
                      </p>
                    </div>
                  </div>
                ))}

                {!history.length && (
                  <p className="text-sm text-slate-400">
                    No history available.
                  </p>
                )}
              </div>

              {/* Extracted text */}
              {selected.extracted_text && (
                <>
                  <h4 className="mb-3 mt-6 font-bold">Extracted Text</h4>

                  <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded-xl bg-slate-50 p-4 text-xs leading-6 text-slate-600">
                    {selected.extracted_text}
                  </pre>
                </>
              )}
            </section>
          )}

          <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-5 text-xs text-slate-400">
            <span>DocuMind AI · Financial Document Intelligence</span>
            <span>Powered by FastAPI · PostgreSQL · Celery</span>
          </footer>

        </div>
      </section>
    </main>
  );
}
