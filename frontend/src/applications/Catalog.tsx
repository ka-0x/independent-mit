import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { api, results } from "../services/api";
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, Notice } from "../components/ui";

export default function Catalog() {
  const { isAdmin } = useAuth();
  const [search, setSearch] = useState("");
  const [dept, setDept] = useState("");
  const [ordering, setOrdering] = useState("code");
  const [page, setPage] = useState(1);
  const [compareCodes, setCompareCodes] = useState<string[]>([]);
  const [showCompare, setShowCompare] = useState(false);
  const [showImport, setShowImport] = useState(false);
  const [importText, setImportText] = useState("");
  const [importMsg, setImportMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  const query = useMemo(() => {
    const p = new URLSearchParams();
    if (search) p.set("search", search);
    if (dept) p.set("department", dept);
    if (ordering) p.set("ordering", ordering);
    p.set("page", String(page));
    return p.toString();
  }, [search, dept, ordering, page]);
  const courses = useApi<any>(`/courses/?${query}`, [query]);
  useEffect(() => {
    setPage(1);
  }, [search, dept, ordering]);
  const depts = useApi<any>("/departments/");
  const comparisons = useApi<any>(compareCodes.length ? `/courses/compare/?codes=${encodeURIComponent(compareCodes.join(","))}` : null, [compareCodes.join(",")]);

  const list = results(courses.data);
  const toggleCompare = (code: string) => setCompareCodes((codes) => (codes.includes(code) ? codes.filter((x) => x !== code) : codes.length >= 4 ? codes : [...codes, code]));

  const runImport = async () => {
    setBusy(true);
    setImportMsg(null);
    try {
      const payload = JSON.parse(importText);
      const res = await api.post("/catalog/import/", payload);
      setImportMsg(`Imported: ${JSON.stringify(res.created)}${res.errors?.length ? ` — errors: ${res.errors.join("; ")}` : ""}`);
      courses.reload();
    } catch (e: any) {
      setImportMsg(`Import failed: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        eyebrow="Application 04"
        title="Course Catalog"
        lede="The authoritative subject database. Entries marked UNVERIFIED require academic review against official MIT documentation before they are used for formal requirements."
        actions={isAdmin ? <button className="btn btn-primary" onClick={() => setShowImport(true)}>Import catalogue JSON</button> : undefined}
      />
      <Notice tone="warning">
        <strong>Academic data integrity</strong>
        Every sample entry is labelled UNVERIFIED — REQUIRES ACADEMIC REVIEW. Descriptions are original Independent MIT drafts, not official MIT course descriptions.
      </Notice>

      <div className="filter-bar">
        <input type="search" placeholder="Search by course number, title or description…" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search courses" />
        <select value={dept} onChange={(e) => setDept(e.target.value)} aria-label="Filter by department">
          <option value="">All departments</option>
          {results(depts.data).map((d: any) => <option key={d.code} value={d.code}>{d.code} — {d.name}</option>)}
        </select>
        <select value={ordering} onChange={(e) => setOrdering(e.target.value)} aria-label="Sort courses">
          <option value="code">Sort: course number</option>
          <option value="title">Sort: title</option>
          <option value="-units">Sort: units (high to low)</option>
        </select>
        <button className="btn" disabled={compareCodes.length < 2} onClick={() => setShowCompare(true)}>Compare selected ({compareCodes.length})</button>
      </div>

      <ErrorBox message={courses.error} onRetry={courses.reload} />
      <div className="card">
        {courses.loading && <Loading />}
        {!courses.loading && list.length === 0 && <div className="empty"><strong>No courses found</strong>Change the search or filter.</div>}
        {list.map((c: any) => (
          <div className="course-card" key={c.id}>
            <div className="row-between">
              <div>
                <span className="course-code">{c.code}</span> <span className="small">· {c.department_name}</span>{" "}
                {c.is_verified ? <Badge tone="success">Verified</Badge> : <Badge tone="warning">UNVERIFIED</Badge>} <Badge tone="outline">{c.units} units</Badge>
              </div>
              <div className="row">
                <label className="small row" style={{ gap: 4 }}><input type="checkbox" checked={compareCodes.includes(c.code)} onChange={() => toggleCompare(c.code)} /> Compare</label>
                <button className="btn btn-sm" onClick={() => navigate(`/catalog/${c.id}`)}>View course</button>
              </div>
            </div>
            <h3><Link to={`/catalog/${c.id}`}>{c.title}</Link></h3>
            <p>{c.description}</p>
            {c.prerequisite_codes?.length > 0 && <div className="small mono" style={{ marginTop: 4 }}>Prerequisites: {c.prerequisite_codes.join(", ")}</div>}
          </div>
        ))}
      </div>

      {(() => {
        const totalCount = courses.data?.count ?? list.length;
        const pageSize = 50;
        const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));
        return (
          <div className="row" style={{ justifyContent: "space-between", marginTop: 12 }}>
            <span className="small">{totalCount} result{totalCount === 1 ? "" : "s"} · Page {page} of {totalPages}</span>
            <div className="row" style={{ gap: 8 }}>
              <button className="btn btn-sm" disabled={page <= 1 || courses.loading} onClick={() => setPage((p) => Math.max(1, p - 1))}>Previous</button>
              <button className="btn btn-sm" disabled={page >= totalPages || courses.loading} onClick={() => setPage((p) => Math.min(totalPages, p + 1))}>Next</button>
            </div>
          </div>
        );
      })()}

      {showCompare && (
        <Modal title="Course comparison" onClose={() => setShowCompare(false)}>
          <div className="scroll-x">
            <table className="data">
              <thead><tr><th>Field</th>{results(comparisons.data).map((c: any) => <th key={c.id}>{c.code}</th>)}</tr></thead>
              <tbody>
                <tr><td>Title</td>{results(comparisons.data).map((c: any) => <td key={c.id}>{c.title}</td>)}</tr>
                <tr><td>Units</td>{results(comparisons.data).map((c: any) => <td key={c.id} className="num">{c.units}</td>)}</tr>
                <tr><td>Department</td>{results(comparisons.data).map((c: any) => <td key={c.id}>{c.department_name}</td>)}</tr>
                <tr><td>Prerequisites</td>{results(comparisons.data).map((c: any) => <td key={c.id} className="mono">{c.prerequisites.map((p: any) => p.code).join(", ") || "None listed"}</td>)}</tr>
                <tr><td>Assessment</td>{results(comparisons.data).map((c: any) => <td key={c.id}>{c.assessment_structure || "—"}</td>)}</tr>
                <tr><td>Source</td>{results(comparisons.data).map((c: any) => <td key={c.id}>{c.source_reference}</td>)}</tr>
              </tbody>
            </table>
          </div>
        </Modal>
      )}

      {showImport && (
        <Modal
          title="Import catalogue JSON"
          onClose={() => setShowImport(false)}
          footer={<><button className="btn" onClick={() => setShowImport(false)}>Close</button><button className="btn btn-primary" disabled={busy} onClick={runImport}>{busy ? "Importing…" : "Validate and import"}</button></>}
        >
          <Field label="Paste a catalogue payload" hint="Format: {departments, terms, courses, prerequisites, offerings}. See academic_data/courses/sample-catalog.json.">
            <textarea className="code" style={{ minHeight: 200 }} value={importText} onChange={(e) => setImportText(e.target.value)} placeholder='{"departments": [...], "courses": [...]}' />
          </Field>
          {importMsg && <Notice tone={importMsg.startsWith("Imported") ? "success" : "error"}>{importMsg}</Notice>}
        </Modal>
      )}
    </div>
  );
}
