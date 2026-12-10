
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity, AlertCircle, AlertTriangle, ArrowUpRight, CheckCircle2,
  ChevronDown, ChevronRight, ClipboardList, CloudUpload, FileSpreadsheet,
  FileText, Filter, Gauge, LayoutDashboard, Menu, RefreshCw, Search,
  Settings, ShieldCheck, Upload, X, Zap, Clock3, FileCheck2, GitCompareArrows, ClipboardCheck, Download, Printer, History, Archive, CalendarDays
} from "lucide-react";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000";
const API_URL = `${API_BASE}/analyze-tender`;
const ACCEPTED_FILES = ".pdf,.xlsx,.xls,.png,.jpg,.jpeg";

function apiFetch(url, options = {}) {
  const token = localStorage.getItem("tenderiq_access_token");
  const headers = { ...(options.headers || {}) };
  if (token) headers.Authorization = `Bearer ${token}`;
  return fetch(url, { ...options, headers });
}

function formatValue(value) {
  if (value === null || value === undefined || value === "") return "Not extracted";
  if (typeof value === "object") {
    const val = value.value ?? value.min ?? "";
    const unit = value.unit ?? "";
    if (Array.isArray(value)) return value.map(formatValue).join(" – ");
    if (val !== "") return `${val} ${unit}`.trim();
    return JSON.stringify(value);
  }
  return String(value);
}

function getFileIcon(name = "") {
  const ext = name.split(".").pop()?.toLowerCase();
  return ext === "xlsx" || ext === "xls" ? FileSpreadsheet : FileText;
}

function buildSourceUrl(analysisId, filename, pageNumber) {
  if (!analysisId || !filename) return "";
  const token = localStorage.getItem("tenderiq_access_token") || "";
  const url = `http://127.0.0.1:8000/documents/${encodeURIComponent(analysisId)}/${encodeURIComponent(filename)}?access_token=${encodeURIComponent(token)}`;
  return pageNumber ? `${url}#page=${Number(pageNumber)}` : url;
}

function openSourceDocument(analysisId, filename, pageNumber) {
  const url = buildSourceUrl(analysisId, filename, pageNumber);
  if (url) window.open(url, "_blank", "noopener,noreferrer");
}

const authInputStyle = {display:"block",width:"100%",boxSizing:"border-box",marginTop:6,padding:"11px 12px",border:"1px solid #dbe2ea",borderRadius:9,fontSize:14,outline:"none"};

function App() {
  const [authUser, setAuthUser] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [authMode, setAuthMode] = useState("login");
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authConfirm, setAuthConfirm] = useState("");
  const [authError, setAuthError] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const fileInput = useRef(null);
  const [files, setFiles] = useState([]);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [reportDownload, setReportDownload] = useState("");
  const [reportDownloadError, setReportDownloadError] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [activePage, setActivePage] = useState("Overview");
  const [search, setSearch] = useState("");
  const [reviewFilter, setReviewFilter] = useState("all");
  const [selectedPump, setSelectedPump] = useState(null);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [reviewRecords, setReviewRecords] = useState({});
  const [reviewLoadedFor, setReviewLoadedFor] = useState("");
  const [reviewSaveError, setReviewSaveError] = useState("");
  const [reviewHistory, setReviewHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [savedAnalyses, setSavedAnalyses] = useState([]);
  const [analysisSearch, setAnalysisSearch] = useState("");
  const [analysesLoading, setAnalysesLoading] = useState(false);
  const [analysesError, setAnalysesError] = useState("");
  const [openingAnalysisId, setOpeningAnalysisId] = useState("");
  const [theme, setTheme] = useState(() => localStorage.getItem("tenderiq_theme") || "light");
  const [conditionQuery, setConditionQuery] = useState("");
  const [conditionFilter, setConditionFilter] = useState("all");
  const [conditionItems, setConditionItems] = useState([]);
  const [conditionsLoadedFor, setConditionsLoadedFor] = useState("");
  const [conditionDraft, setConditionDraft] = useState({ category: "General", text: "", priority: "routine" });
  const [editingConditionId, setEditingConditionId] = useState("");
  const [showConditionForm, setShowConditionForm] = useState(false);
 
  const [tenderMeta, setTenderMeta] = useState(() => JSON.parse(localStorage.getItem("tenderiq_tender_meta") || "{}"));
  const [showArchivedTenders, setShowArchivedTenders] = useState(false);
  const analysisId = result?.analysis_id || "";

  useEffect(() => {
    localStorage.setItem("tenderiq_theme", theme);
    const dark = theme === "dark" || (theme === "system" && window.matchMedia?.("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, [theme]);

  useEffect(() => {
    if (!analysisId) { setConditionItems([]); setConditionsLoadedFor(""); return; }
    const key = `tenderiq_conditions_${analysisId}`;
    const saved = localStorage.getItem(key);
    let items = result?.non_technical_requirements || [];
    if (saved) { try { items = JSON.parse(saved); } catch { /* use extracted source records */ } }
    setConditionItems(items.map((item, index) => ({ ...item, id: item.id || `extracted-${index}`, status: item.status || "pending" })));
    setConditionsLoadedFor(analysisId);
  }, [analysisId]);

  useEffect(() => {
    if (analysisId && conditionsLoadedFor === analysisId) localStorage.setItem(`tenderiq_conditions_${analysisId}`, JSON.stringify(conditionItems));
  }, [analysisId, conditionsLoadedFor, conditionItems]);

  useEffect(() => {
    localStorage.setItem("tenderiq_tender_meta", JSON.stringify(tenderMeta));
  }, [tenderMeta]);

  function normalizeCondition(value = "") {
    return String(value).toLowerCase().replace(/[^a-z0-9]+/g, " ").trim().replace(/\s+/g, " ");
  }

  const deduplicatedConditions = useMemo(() => {
    const groups = new Map();
    conditionItems.forEach((item, index) => {
      const key = `${normalizeCondition(item.category)}::${normalizeCondition(item.text)}`;
      if (!normalizeCondition(item.text)) return;
      if (!groups.has(key)) groups.set(key, { ...item, id: item.id || `condition-${index}`, duplicateCount: 0, sources: item.sources || (item.source ? [item.source] : []) });
      else {
        const existing = groups.get(key);
        existing.duplicateCount += 1;
        const source = item.source;
        if (source && !existing.sources.some((s) => s?.filename === source.filename && s?.location?.page_number === source.location?.page_number)) existing.sources.push(source);
      }
    });
    return Array.from(groups.values());
  }, [conditionItems]);

  function saveCondition() {
    const text = conditionDraft.text.trim();
    if (!text) return;
    const existing = editingConditionId ? conditionItems.find(x => x.id === editingConditionId) : null;
    const record = { ...existing, ...conditionDraft, id: editingConditionId || `manual-${Date.now()}`, status: existing?.status || "pending", manually_added: existing?.manually_added ?? true };
    if (editingConditionId && existing) {
      const oldKey = conditionGroupKey(existing);
      setConditionItems(current => current.map(x => conditionGroupKey(x) === oldKey ? { ...x, ...conditionDraft } : x));
    } else {
      setConditionItems(current => [...current, record]);
    }
    setConditionDraft({ category: "General", text: "", priority: "routine" });
    setEditingConditionId("");
    setShowConditionForm(false);
  }

  function editCondition(item) {
    setConditionDraft({ category: item.category || "General", text: item.text || "", priority: item.priority || "routine" });
    setEditingConditionId(item.id);
    setShowConditionForm(true);
  }

  function conditionGroupKey(item) { return `${normalizeCondition(item.category)}::${normalizeCondition(item.text)}`; }

  function updateConditionStatus(id, status) {
    const target = conditionItems.find(item => item.id === id);
    if (!target) return;
    const key = conditionGroupKey(target);
    setConditionItems(current => current.map(item => conditionGroupKey(item) === key ? { ...item, status } : item));
  }

  function removeCondition(id) {
    const target = conditionItems.find(item => item.id === id);
    if (target && window.confirm("Delete this condition and its exact duplicate excerpts? You can restore it later.")) {
      const key = conditionGroupKey(target);
      setConditionItems(current => current.map(item => conditionGroupKey(item) === key ? { ...item, deleted: true } : item));
    }
  }

  function restoreCondition(id) {
    const target = conditionItems.find(item => item.id === id);
    if (!target) return;
    const key = conditionGroupKey(target);
    setConditionItems(current => current.map(item => conditionGroupKey(item) === key ? { ...item, deleted: false } : item));
  }

  function updateTenderMeta(id, changes) {
    setTenderMeta(current => ({ ...current, [id]: { ...(current[id] || {}), ...changes } }));
  }

  function renameTender(item) {
    const title = window.prompt("Enter a tender title", item.title || "Tender");
    if (title?.trim()) updateTenderMeta(item.analysis_id, { title: title.trim() });
  }

  function setTenderArchived(item, archived) {
    updateTenderMeta(item.analysis_id, { archived });
  }

  function hideTender(item) {
    if (window.confirm("Hide this tender from your TenderIQ list? The original analysis remains on the server.")) updateTenderMeta(item.analysis_id, { hidden: true });
  }

  useEffect(() => {
    const token = localStorage.getItem("tenderiq_access_token");
    if (!token) { setAuthReady(true); return; }
    apiFetch(`${API_BASE}/auth/me`)
      .then(async (response) => { const data = await response.json().catch(() => ({})); if (!response.ok) throw new Error(data.detail || "Session expired"); return data.user; })
      .then((user) => setAuthUser(user))
      .catch(() => { localStorage.removeItem("tenderiq_access_token"); setAuthUser(null); })
      .finally(() => setAuthReady(true));
  }, []);

  async function submitAuth(event) {
    event.preventDefault(); setAuthError("");
    if (authMode === "register" && authPassword !== authConfirm) { setAuthError("Passwords do not match."); return; }
    setAuthBusy(true);
    try {
      const response = await fetch(`${API_BASE}/auth/${authMode}`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(authMode === "register" ? { name: authName, email: authEmail, password: authPassword } : { email: authEmail, password: authPassword }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Authentication failed.");
      localStorage.setItem("tenderiq_access_token", data.access_token);
      setAuthUser(data.user); setAuthPassword(""); setAuthConfirm(""); setAuthError("");
    } catch (error) { setAuthError(error.message); }
    finally { setAuthBusy(false); }
  }

  function logout() {
    localStorage.removeItem("tenderiq_access_token");
    setAuthUser(null); setResult(null); setFiles([]); setReviewRecords({}); setReviewHistory([]); setActivePage("Overview");
  }

  async function loadSavedAnalyses(searchText = analysisSearch) {
    setAnalysesLoading(true);
    setAnalysesError("");
    try {
      const response = await apiFetch(`${API_BASE}/analyses?search=${encodeURIComponent(searchText)}`);
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Could not load tender list (${response.status})`);
      setSavedAnalyses(data.analyses || []);
    } catch (loadError) {
      setAnalysesError(loadError.message);
    } finally {
      setAnalysesLoading(false);
    }
  }

  async function openSavedAnalysis(id) {
    setOpeningAnalysisId(id);
    setAnalysesError("");
    try {
      const response = await apiFetch(`${API_BASE}/analyses/${encodeURIComponent(id)}`);
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Could not open analysis (${response.status})`);
      setResult(data);
      setFiles([]);
      setSelectedPump(null);
      setSearch("");
      setReviewFilter("all");
      setActivePage("Overview");
    } catch (openError) {
      setAnalysesError(openError.message);
    } finally {
      setOpeningAnalysisId("");
    }
  }

  useEffect(() => {
    if (authUser) loadSavedAnalyses("");
  }, [authUser?.id]);

  useEffect(() => {
    if (activePage === "Tender Management" && authUser) loadSavedAnalyses(analysisSearch);
  }, [activePage]);

  useEffect(() => {
    if (!analysisId) {
      setReviewRecords({});
      setReviewLoadedFor("");
      return;
    }

    let cancelled = false;
    setReviewRecords({});
    setReviewLoadedFor("");
    setReviewSaveError("");

    apiFetch(`${API_BASE}/analyses/${encodeURIComponent(analysisId)}/reviews`)
      .then(async (response) => {
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.detail || `Could not load reviews (${response.status})`);
        return data;
      })
      .then((data) => {
        if (cancelled) return;
        setReviewRecords(data.records || {});
        setReviewLoadedFor(analysisId);
      })
      .catch((loadError) => {
        if (cancelled) return;
        setReviewRecords({});
        setReviewLoadedFor(analysisId);
        setReviewSaveError(`Review records could not be loaded from the backend: ${loadError.message}`);
      });

    return () => { cancelled = true; };
  }, [analysisId]);

  useEffect(() => {
    if (!analysisId) {
      setReviewHistory([]);
      setHistoryError("");
      return;
    }
    let cancelled = false;
    setHistoryLoading(true);
    setHistoryError("");
    apiFetch(`${API_BASE}/analyses/${encodeURIComponent(analysisId)}/review-history`)
      .then(async (response) => {
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.detail || `Could not load review history (${response.status})`);
        return data;
      })
      .then((data) => { if (!cancelled) setReviewHistory(data.history || []); })
      .catch((loadError) => { if (!cancelled) setHistoryError(loadError.message); })
      .finally(() => { if (!cancelled) setHistoryLoading(false); });
    return () => { cancelled = true; };
  }, [analysisId]);

  async function refreshReviewHistory() {
    if (!analysisId) return;
    try {
      const response = await apiFetch(`${API_BASE}/analyses/${encodeURIComponent(analysisId)}/review-history`);
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Could not refresh history (${response.status})`);
      setReviewHistory(data.history || []);
      setHistoryError("");
    } catch (loadError) {
      setHistoryError(loadError.message);
    }
  }

  function reviewKey(pumpId, requirement, index) { return `${pumpId}::${requirement || "requirement"}::${index}`; }

  async function updateReview(key, changes) {
    const updatedRecord = {
      status: "pending",
      correctedValue: "",
      comment: "",
      ...(reviewRecords[key] || {}),
      ...changes,
    };
    setReviewRecords((current) => ({ ...current, [key]: updatedRecord }));
    setReviewSaveError("");

    if (!analysisId || reviewLoadedFor !== analysisId) return;

    try {
      const response = await apiFetch(`${API_BASE}/analyses/${encodeURIComponent(analysisId)}/reviews`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ key, record: updatedRecord }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Save failed (${response.status})`);
      refreshReviewHistory();
    } catch (saveError) {
      setReviewSaveError(`Could not save review to the backend: ${saveError.message}`);
    }
  }

  const summary = result?.summary || {};
  const pumps = result?.pumps || [];
  const equipment = result?.equipment || [];
  const documents = result?.documents?.processed || [];
  const amendmentRows = useMemo(() => {
    return pumps.flatMap((pump) => (pump.requirements || [])
      .filter((req) => req.is_amended || (req.superseded_values || []).length > 0)
      .map((req, index) => ({
        id: `${pump.pump_id}-${req.requirement || "requirement"}-${index}`,
        pumpId: pump.pump_id,
        requirement: req.requirement || "Requirement",
        currentValue: req.value,
        previousValues: req.superseded_values || [],
        source: req.source || {},
        evidence: req.evidence_text || "",
      })));
  }, [pumps]);

  const reviewRows = useMemo(() => pumps.flatMap((pump) => (pump.requirements || []).map((req, index) => {
    const key = reviewKey(pump.pump_id, req.requirement, index);
    return { key, pumpId: pump.pump_id, requirement: req.requirement || "Requirement", value: req.value, evidence: req.evidence_text || "", source: req.source || {}, confidence: req.confidence || "", record: reviewRecords[key] || { status: "pending", correctedValue: "", comment: "" } };
  })), [pumps, reviewRecords]);
  const reviewCounts = useMemo(() => reviewRows.reduce((counts, row) => { counts[row.record.status || "pending"] = (counts[row.record.status || "pending"] || 0) + 1; return counts; }, { pending: 0, verified: 0, incorrect: 0, needs_review: 0 }), [reviewRows]);

  function exportReportRegister() {
    const rows = [["Pump ID", "Requirement", "Extracted value", "Previous value(s)", "Corrected value", "Review status", "Reviewer comment", "Evidence", "Source file", "Page", "Confidence", "Amended"]];
    reviewRows.forEach((r) => {
      const pump = pumps.find((item) => item.pump_id === r.pumpId);
      const reqIndex = (pump?.requirements || []).findIndex((item, index) => item.requirement === r.requirement && reviewKey(r.pumpId, item.requirement, index) === r.key);
      const req = reqIndex >= 0 ? pump.requirements[reqIndex] : {};
      rows.push([r.pumpId, r.requirement, formatValue(r.value), (req.superseded_values || []).map(formatValue).join(" | "), r.record.correctedValue || "", r.record.status || "pending", r.record.comment || "", r.evidence, r.source.filename || "", r.source.location?.page_number || "", r.confidence, req.is_amended ? "Yes" : "No"]);
    });
    const csv = rows.map((row) => row.map((cell) => `"${String(cell ?? "").replaceAll('"', '""')}"`).join(",")).join("\r\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a"); link.href = url; link.download = `TenderIQ-analysis-register-${analysisId || "analysis"}.csv`; link.click(); URL.revokeObjectURL(url);
  }

  function exportReviewRegister() {
    const rows = [["Pump ID", "Requirement", "Extracted value", "Corrected value", "Review status", "Comment", "Source file", "Page"]];
    reviewRows.forEach((r) => rows.push([r.pumpId, r.requirement, formatValue(r.value), r.record.correctedValue, r.record.status, r.record.comment, r.source.filename || "", r.source.location?.page_number || ""]));
    const csv = rows.map((row) => row.map((cell) => `"${String(cell ?? "").replaceAll('"', '""')}"`).join(",")).join("\r\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a"); link.href = url; link.download = `TenderIQ-review-register-${analysisId || "analysis"}.csv`; link.click(); URL.revokeObjectURL(url);
  }

  const filteredPumps = useMemo(() => {
    return pumps.filter((pump) => {
      const matchesSearch =
        (pump.pump_id || "").toLowerCase().includes(search.toLowerCase()) ||
        (pump.requirements || []).some((r) =>
          (r.requirement || "").toLowerCase().includes(search.toLowerCase())
        );

      const needsReview = Boolean(pump.needs_review);
      const matchesReview =
        reviewFilter === "all" ||
        (reviewFilter === "review" && needsReview) ||
        (reviewFilter === "verified" && !needsReview);

      return matchesSearch && matchesReview;
    });
  }, [pumps, search, reviewFilter]);

  function addFiles(fileList) {
    const incoming = Array.from(fileList || []);
    const valid = incoming.filter((file) =>
      /\.(pdf|xlsx|xls|png|jpe?g)$/i.test(file.name)
    );

    if (valid.length !== incoming.length) {
      setError("Some files were skipped. Upload PDF, Excel, PNG or JPG files only.");
    } else {
      setError("");
    }

    setFiles((current) => {
      const combined = [...current];
      valid.forEach((file) => {
        if (!combined.some((item) => item.name === file.name && item.size === file.size)) {
          combined.push(file);
        }
      });
      return combined;
    });
  }

  function removeFile(index) {
    setFiles((current) => current.filter((_, i) => i !== index));
  }

  async function analyzeTender() {
    if (!files.length) {
      setError("Please select at least one tender document.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);
    setSelectedPump(null);

    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));

    try {
      const response = await apiFetch(API_URL, {
        method: "POST",
        body: formData,
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(data.detail || data.message || `Server error (${response.status})`);
      }

      setResult(data);
      loadSavedAnalyses("");
      setActivePage("Overview");
    } catch (err) {
      setError(
        err.message.includes("Failed to fetch")
          ? "Cannot connect to the backend. Make sure FastAPI is running at http://127.0.0.1:8000."
          : err.message
      );
    } finally {
      setLoading(false);
    }
  }

  async function downloadServerReport(format) {
    if (!analysisId || !["pdf", "excel"].includes(format)) return;
    setReportDownload(format);
    setReportDownloadError("");
    try {
      const response = await apiFetch(`${API_BASE}/analyses/${encodeURIComponent(analysisId)}/reports/${format}`);
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || `Report download failed (${response.status})`);
      }
      const blobUrl = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = `TenderIQ_Report_${analysisId}.${format === "excel" ? "xlsx" : "pdf"}`;
      link.click();
      URL.revokeObjectURL(blobUrl);
    } catch (downloadError) {
      setReportDownloadError(downloadError.message);
    } finally {
      setReportDownload("");
    }
  }

  function resetWorkspace() {
    setFiles([]);
    setResult(null);
    setError("");
    setSearch("");
    setReviewFilter("all");
    setSelectedPump(null);
    if (fileInput.current) fileInput.current.value = "";
  }

  const navItems = [
    { label: "Overview", icon: LayoutDashboard },
    { label: "Tender Management", icon: Archive },
    { label: "Documents", icon: FileText },
    { label: "Pump Requirements", icon: Gauge },
    { label: "Tender Conditions", icon: ClipboardList },
    { label: "Amendment Tracker", icon: GitCompareArrows },
    { label: "Review Workflow", icon: ClipboardCheck },
    { label: "Review History", icon: History },
    { label: "Reports", icon: FileCheck2 },
  ];

  const activePump = pumps.find((pump) => pump.pump_id === selectedPump);

  if (!authReady) return <div style={{minHeight:"100vh",display:"grid",placeItems:"center",fontFamily:"Inter, sans-serif",color:"#64748b"}}>Loading TenderIQ session...</div>;
  if (!authUser) return (
    <div style={{minHeight:"100vh",display:"grid",placeItems:"center",padding:24,background:"#f5f7fb",fontFamily:"Inter, sans-serif"}}>
      <form onSubmit={submitAuth} style={{width:"100%",maxWidth:420,background:"white",padding:32,borderRadius:20,boxShadow:"0 18px 55px rgba(15,23,42,.10)",border:"1px solid #e5eaf2"}}>
        <div style={{display:"flex",alignItems:"center",gap:12,marginBottom:26}}><div style={{width:44,height:44,borderRadius:13,display:"grid",placeItems:"center",background:"#172554",color:"white"}}><Activity size={23}/></div><div><h1 style={{margin:0,fontSize:25,color:"#111827"}}>TenderIQ</h1><div style={{fontSize:11,letterSpacing:1.5,color:"#64748b"}}>INTELLIGENCE PLATFORM</div></div></div>
        <h2 style={{margin:"0 0 7px",fontSize:22,color:"#111827"}}>{authMode === "login" ? "Welcome back" : "Create your account"}</h2>
        <p style={{margin:"0 0 22px",fontSize:13,color:"#64748b"}}>{authMode === "login" ? "Sign in to access your tender workspace." : "Register to start using TenderIQ."}</p>
        {authMode === "register" && <label style={{display:"block",fontSize:12,fontWeight:600,color:"#334155",marginBottom:6}}>Full name<input required minLength={2} value={authName} onChange={e=>setAuthName(e.target.value)} placeholder="Your name" style={authInputStyle}/></label>}
        <label style={{display:"block",fontSize:12,fontWeight:600,color:"#334155",marginBottom:14}}>Email address<input required type="email" value={authEmail} onChange={e=>setAuthEmail(e.target.value)} placeholder="you@company.com" style={authInputStyle}/></label>
        <label style={{display:"block",fontSize:12,fontWeight:600,color:"#334155",marginBottom:14}}>Password<input required type="password" minLength={8} value={authPassword} onChange={e=>setAuthPassword(e.target.value)} placeholder="At least 8 characters" style={authInputStyle}/></label>
        {authMode === "register" && <label style={{display:"block",fontSize:12,fontWeight:600,color:"#334155",marginBottom:14}}>Confirm password<input required type="password" minLength={8} value={authConfirm} onChange={e=>setAuthConfirm(e.target.value)} placeholder="Re-enter password" style={authInputStyle}/></label>}
        {authError && <div style={{padding:11,borderRadius:9,background:"#fef2f2",color:"#b91c1c",fontSize:12,marginBottom:14}}>{authError}</div>}
        <button type="submit" disabled={authBusy} style={{width:"100%",padding:13,border:0,borderRadius:10,background:"#1d4ed8",color:"white",fontWeight:700,cursor:"pointer",opacity:authBusy ? 0.7 : 1}}>{authBusy ? "Please wait..." : authMode === "login" ? "Sign in" : "Create account"}</button>
        <p style={{fontSize:13,textAlign:"center",color:"#64748b",margin:"20px 0 0"}}>{authMode === "login" ? "New to TenderIQ?" : "Already have an account?"} <button type="button" onClick={()=>{setAuthMode(authMode === "login" ? "register" : "login");setAuthError("");}} style={{border:0,background:"none",color:"#1d4ed8",fontWeight:700,cursor:"pointer"}}>{authMode === "login" ? "Register" : "Login"}</button></p>
        <p style={{fontSize:11,lineHeight:1.5,color:"#94a3b8",textAlign:"center",margin:"18px 0 0"}}>The first account registered becomes the administrator. Later accounts are created as Sales Engineer accounts.</p>
      </form>
    </div>
  );

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><Activity size={23} /></div>
          <div>
            <div className="brand-name">TenderIQ</div>
            <div className="brand-subtitle">INTELLIGENCE PLATFORM</div>
          </div>
          <button className="mobile-close icon-button" onClick={() => setMobileMenu(false)} aria-label="Close menu">
            <X size={19} />
          </button>
        </div>

        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav">
          {navItems.map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={`nav-item ${activePage === label ? "active" : ""}`}
              onClick={() => { setActivePage(label); setMobileMenu(false); setSelectedPump(null); }}
            >
              <Icon size={18} />
              <span>{label}</span>
              {label === "Pump Requirements" && result && <span className="nav-count">{pumps.length}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-status">
            <span className="status-dot" />
            <span>Analysis workspace</span>
            <span className="online-label">Ready</span>
          </div>
          <button className="nav-item muted-nav" onClick={() => setActivePage("Settings")}>
            <Settings size={18} /><span>Settings</span>
          </button>
          <div className="sidebar-footer">
            <div className="footer-avatar">T</div>
            <div className="footer-user">
              <strong>{authUser?.name || "TenderIQ User"}</strong>
              <span>{authUser?.role === "admin" ? "Administrator" : "Sales Engineer"}</span>
            </div>
            <ChevronDown size={16} className="footer-chevron" />
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button menu-button" onClick={() => setMobileMenu(true)} aria-label="Open menu">
              <Menu size={21} />
            </button>
            <div className="breadcrumb">Workspace <ChevronRight size={14} /> <strong>{activePage}</strong></div>
          </div>
          <div className="topbar-right">
            <div className="system-status"><span className="status-dot" /> System ready</div>
            <div style={{display:"flex",alignItems:"center",gap:10}}><div style={{textAlign:"right",lineHeight:1.3}}><strong style={{fontSize:12}}>{authUser?.name}</strong><div style={{fontSize:10,color:"#64748b",textTransform:"capitalize"}}>{authUser?.role === "admin" ? "Administrator" : "Sales Engineer"}</div></div><button className="secondary-button" onClick={logout} style={{padding:"8px 11px"}}>Logout</button></div>
          </div>
        </header>

        <div className="page-content">
          {activePage === "Settings" ? (
            <section className="settings-page">
              <div className="page-heading"><div><div className="eyebrow">PREFERENCES</div><h1>Settings</h1><p>Manage your TenderIQ appearance and workspace preferences.</p></div></div>
              <div className="content-card settings-card">
                <div><h3>Appearance</h3><p>Choose how TenderIQ looks on this device.</p></div>
                <div className="theme-options">
                  {["light", "dark", "system"].map(value => <button key={value} className={`theme-option ${theme === value ? "selected" : ""}`} onClick={() => setTheme(value)}><span className={`theme-preview ${value}`} /><strong>{value[0].toUpperCase() + value.slice(1)}</strong><small>{value === "system" ? "Follow device preference" : `${value} interface`}</small></button>)}
                </div>
              </div>
              <div className="content-card settings-card"><div><h3>Account</h3><p>{authUser?.name || "TenderIQ user"} · {authUser?.email || ""}</p><small>Role: {authUser?.role || "user"}</small></div><button className="secondary-button" onClick={logout}>Sign out</button></div>
              <div className="content-card settings-card"><div><h3>Data and privacy</h3><p>Condition edits and tender list preferences are saved in this browser. Original analysis records remain on the backend.</p><button className="text-button" onClick={() => { if (window.confirm("Clear local TenderIQ preferences and edits from this browser?")) { Object.keys(localStorage).filter(k => k.startsWith("tenderiq_conditions_") || k === "tenderiq_tender_meta").forEach(k => localStorage.removeItem(k)); setConditionItems(result?.non_technical_requirements || []); setTenderMeta({}); } }}>Reset local workspace edits</button></div></div>
            </section>
          ) : (
            <>
              <section className="page-heading">
                <div>
                  <div className="eyebrow">TENDER DOCUMENT INTELLIGENCE</div>
                  <h1>{activePage === "Tender Management" ? "Tender Management" : activePage === "Documents" ? "Document Centre" : activePage === "Pump Requirements" ? "Pump Requirements" : activePage === "Tender Conditions" ? "Tender Conditions" : activePage === "Amendment Tracker" ? "Amendment Tracker" : activePage === "Review Workflow" ? "Review Workflow" : activePage === "Review History" ? "Review History" : activePage === "Reports" ? "Tender Analysis Report" : "Tender Overview"}</h1>
                  <p>
                    {activePage === "Tender Management"
                      ? "Search, reopen and manage your previously processed tender packs."
                      : activePage === "Documents"
                      ? "Upload, process and review your tender documents."
                      : activePage === "Pump Requirements"
                      ? "Explore extracted technical specifications for every pump."
                      : activePage === "Tender Conditions"
                      ? "Review eligibility, deadlines, deposits, submission documents and commercial conditions found in the tender pack."
                      : activePage === "Amendment Tracker"
                      ? "Compare superseded tender values with the latest extracted requirements."
                      : activePage === "Review Workflow"
                      ? "Verify extracted requirements, record corrections and track review progress."
                      : activePage === "Review History"
                      ? "View the saved audit trail of review status changes, corrections and reviewer notes."
                      : activePage === "Reports"
                      ? "Generate a print-ready analysis report and an Excel-compatible requirement register."
                      : "Turn complex tender documents into structured engineering insights."}
                  </p>
                </div>
                <button className="secondary-button" onClick={resetWorkspace}>
                  <RefreshCw size={16} /> New analysis
                </button>
              </section>

              {activePage !== "Tender Management" && activePage !== "Pump Requirements" && activePage !== "Tender Conditions" && activePage !== "Amendment Tracker" && activePage !== "Review Workflow" && activePage !== "Review History" && activePage !== "Reports" && (
                <section className="upload-panel">
                  <div className="section-heading">
                    <div>
                      <h2><CloudUpload size={19} /> Upload tender documents</h2>
                      <p>Add all relevant tender files together for a consolidated analysis.</p>
                    </div>
                    <span className="supported-label">MULTI-FILE UPLOAD</span>
                  </div>

                  <div
                    className={`drop-zone ${dragging ? "dragging" : ""}`}
                    onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={(e) => { e.preventDefault(); setDragging(false); addFiles(e.dataTransfer.files); }}
                    onClick={() => fileInput.current?.click()}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") fileInput.current?.click(); }}
                  >
                    <input
                      ref={fileInput}
                      type="file"
                      accept={ACCEPTED_FILES}
                      multiple
                      hidden
                      onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }}
                    />
                    <div className="upload-icon"><Upload size={22} /></div>
                    <h3>Drop your tender files here</h3>
                    <p>or <span>browse files</span> from your computer</p>
                    <div className="file-types">
                      <span>PDF</span><span>XLSX</span><span>PNG</span><span>JPG</span>
                      <small>Maximum file size depends on server configuration</small>
                    </div>
                  </div>

                  {files.length > 0 && (
                    <div className="selected-files">
                      <div className="selected-files-heading">
                        <strong>{files.length} selected file{files.length !== 1 ? "s" : ""}</strong>
                        <button className="text-button" onClick={() => setFiles([])}>Clear all</button>
                      </div>
                      <div className="file-list">
                        {files.map((file, index) => {
                          const FileIcon = getFileIcon(file.name);
                          return (
                            <div className="file-row" key={`${file.name}-${file.size}-${index}`}>
                              <div className="file-type-icon"><FileIcon size={18} /></div>
                              <div className="file-meta">
                                <strong>{file.name}</strong>
                                <span>{(file.size / (1024 * 1024)).toFixed(2)} MB</span>
                              </div>
                              <CheckCircle2 className="file-check" size={17} />
                              <button className="icon-button remove-file" onClick={() => removeFile(index)} aria-label={`Remove ${file.name}`}>
                                <X size={16} />
                              </button>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {error && <div className="error-message"><AlertCircle size={17} />{error}</div>}

                  <div className="upload-actions">
                    <span className="upload-hint"><ShieldCheck size={15} /> Files are processed by your local backend</span>
                    <button className="primary-button" onClick={analyzeTender} disabled={loading || files.length === 0}>
                      {loading ? <><span className="spinner" /> Analysing documents...</> : <><Zap size={16} /> Analyse tender <ArrowUpRight size={16} /></>}
                    </button>
                  </div>
                </section>
              )}

              {loading && (
                <div className="processing-banner">
                  <div className="processing-spinner"><RefreshCw size={20} /></div>
                  <div><strong>Processing your tender documents</strong><p>Extracting document content and identifying pump requirements. Please wait.</p></div>
                </div>
              )}

              {activePage === "Tender Management" && (
                <section className="content-card tender-management" style={{padding:22}}>
                  <div className="card-heading" style={{marginBottom:16}}>
                    <div><h3>Tender workspace</h3><p>{savedAnalyses.filter(x => !tenderMeta[x.analysis_id]?.hidden && Boolean(tenderMeta[x.analysis_id]?.archived) === showArchivedTenders).length} {showArchivedTenders ? "archived" : "active"} tender records</p></div>
                    <div className="toolbar-actions">
                      <button className="secondary-button" onClick={() => setShowArchivedTenders(v => !v)}>{showArchivedTenders ? "View active" : "View archived"}</button>
                      <button className="secondary-button" onClick={() => loadSavedAnalyses(analysisSearch)} disabled={analysesLoading}><RefreshCw size={15}/> Refresh</button>
                    </div>
                  </div>
                  <div className="search-box" style={{maxWidth:520,marginBottom:18}}><Search size={16}/><input value={analysisSearch} onChange={e=>setAnalysisSearch(e.target.value)} onKeyDown={e=>{if(e.key === "Enter") loadSavedAnalyses(analysisSearch);}} placeholder="Search tender analyses by title..."/><button className="text-button" onClick={()=>loadSavedAnalyses(analysisSearch)}>Search</button></div>
                  {analysesError && <div className="error-message" style={{marginBottom:14}}><AlertCircle size={16}/>{analysesError}</div>}
                  {analysesLoading ? <div className="empty-table">Loading saved tender analyses...</div> : (
                    <div className="tender-grid">
                      {savedAnalyses.filter(item => !tenderMeta[item.analysis_id]?.hidden && Boolean(tenderMeta[item.analysis_id]?.archived) === showArchivedTenders).map(item => {
                        const meta = tenderMeta[item.analysis_id] || {};
                        return <article className="tender-card" key={item.analysis_id}>
                          <div className="tender-card-top"><span className="tender-icon"><FileCheck2 size={19}/></span><span className="review-badge">{meta.archived ? "Archived" : (meta.status || item.status || "Saved")}</span></div>
                          <h3>{meta.title || item.title || "Untitled tender"}</h3>
                          <p className="tender-id">ID: {item.analysis_id}</p>
                          <div className="tender-meta"><span><CalendarDays size={13}/>{item.created_at ? new Date(item.created_at).toLocaleDateString() : "Date unavailable"}</span><span>{item.summary?.total_documents ?? 0} documents</span><span>{item.summary?.total_pumps ?? 0} pumps</span></div>
                          <label className="field-label">Tender status<select value={meta.status || "Under Review"} onChange={e=>updateTenderMeta(item.analysis_id,{status:e.target.value})}><option>New</option><option>Under Review</option><option>In Progress</option><option>Submitted</option><option>Won</option><option>Lost</option></select></label>
                          <div className="tender-actions">
                            <button className="primary-button" onClick={()=>openSavedAnalysis(item.analysis_id)} disabled={openingAnalysisId === item.analysis_id}>{openingAnalysisId === item.analysis_id ? "Opening..." : "Open analysis"}</button>
                            <button className="outline-button" onClick={()=>renameTender(item)}>Rename</button>
                            <button className="outline-button" onClick={()=>setTenderArchived(item,!meta.archived)}>{meta.archived ? "Restore" : "Archive"}</button>
                            <button className="outline-button danger-action" onClick={()=>hideTender(item)}>Hide</button>
                          </div>
                        </article>;
                      })}
                      {!savedAnalyses.some(item => !tenderMeta[item.analysis_id]?.hidden && Boolean(tenderMeta[item.analysis_id]?.archived) === showArchivedTenders) && <div className="empty-table">{showArchivedTenders ? "No archived tenders." : "No active tenders found. Upload and analyse a tender pack first."}</div>}
                    </div>
                  )}
                  <p className="storage-note">Tender status, custom titles and archive preferences are stored locally in this browser. Hiding a record does not delete the original backend analysis.</p>
                </section>
              )}

              {activePage === "Tender Conditions" && result && (
                <section className="content-card conditions-panel" style={{ marginTop: 22, padding: 22 }}>
                  <div className="card-heading">
                    <div><h3>Non-technical tender conditions</h3><p>Exact duplicate excerpts are grouped by normalized category and text. Similar clauses with different wording or values are kept separate.</p></div>
                    <button className="primary-button" onClick={() => { setEditingConditionId(""); setConditionDraft({category:"General",text:"",priority:"routine"}); setShowConditionForm(true); }}>+ Add condition</button>
                  </div>
                  <div className="condition-summary"><span>{deduplicatedConditions.filter(x=>!x.deleted).length} unique conditions</span><span>{deduplicatedConditions.reduce((n,x)=>n+x.duplicateCount,0)} exact duplicates grouped</span><span>{deduplicatedConditions.filter(x=>x.status==="approved").length} approved</span></div>
                  <div className="condition-toolbar">
                    <div className="search-box"><Search size={15}/><input value={conditionQuery} onChange={e=>setConditionQuery(e.target.value)} placeholder="Search conditions..."/></div>
                    <select value={conditionFilter} onChange={e=>setConditionFilter(e.target.value)}><option value="all">All active</option><option value="pending">Pending</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="deleted">Deleted</option></select>
                  </div>
                  {showConditionForm && <form className="condition-form" onSubmit={e=>{e.preventDefault();saveCondition();}}>
                    <h3>{editingConditionId ? "Edit condition" : "Add condition"}</h3>
                    <label className="field-label">Category<input value={conditionDraft.category} onChange={e=>setConditionDraft(v=>({...v,category:e.target.value}))} required placeholder="Eligibility, payment, delivery..."/></label>
                    <label className="field-label">Condition text<textarea value={conditionDraft.text} onChange={e=>setConditionDraft(v=>({...v,text:e.target.value}))} required rows={4} placeholder="Enter the complete tender condition"/></label>
                    <label className="field-label">Priority<select value={conditionDraft.priority} onChange={e=>setConditionDraft(v=>({...v,priority:e.target.value}))}><option value="routine">Routine</option><option value="important">Important</option><option value="critical">Critical</option></select></label>
                    <div className="toolbar-actions"><button type="submit" className="primary-button">Save condition</button><button type="button" className="secondary-button" onClick={()=>setShowConditionForm(false)}>Cancel</button></div>
                  </form>}
                  <div className="condition-list">
                    {deduplicatedConditions.filter(item => {
                      const status = item.deleted ? "deleted" : (item.status || "pending");
                      const matchesStatus = conditionFilter === "all" ? !item.deleted : status === conditionFilter;
                      const matchesQuery = `${item.category} ${item.text}`.toLowerCase().includes(conditionQuery.toLowerCase());
                      return matchesStatus && matchesQuery;
                    }).map(item => <article className="condition-item" key={item.id}>
                      <div className="condition-heading"><div><strong>{item.category || "General"}</strong>{item.manually_added && <span className="small-count">Manual</span>}{item.duplicateCount > 0 && <span className="duplicate-badge">{item.duplicateCount} duplicate{item.duplicateCount===1?"":"s"} grouped</span>}</div><span className={item.priority==="critical"?"amended-badge":"review-badge"}>{String(item.priority||"routine").toUpperCase()}</span></div>
                      <p>{item.text}</p>
                      <div className="condition-source">Obligation: {item.obligation || "unclear"} · Criticality: {item.criticality || item.priority || "low"} · {item.criticality_reason || "Reason unavailable"} · Confidence: {item.criticality_confidence || "unknown"}{item.review_status === "needs_review" && " · Manual review needed"}</div>
                      <div className="condition-source">{(item.sources || (item.source ? [item.source] : [])).map((src,i)=><span key={i}>{src?.filename || "Source unavailable"}{src?.location?.page_number ? ` · Page ${src.location.page_number}` : ""}{src?.location?.sheet_name ? ` · ${src.location.sheet_name}` : ""}{src?.filename && <button className="text-button" onClick={()=>openSourceDocument(result.analysis_id,src.filename,src.location?.page_number)}>Open source</button>}</span>)}</div>
                      <div className="condition-actions">
                        {item.deleted ? <button className="outline-button" onClick={()=>restoreCondition(item.id)}>Restore</button> : <>
                          <span className={`status-chip ${item.status||"pending"}`}>{item.status || "pending"}</span>
                          <button className="outline-button" onClick={()=>editCondition(item)}>Edit</button>
                          <button className="outline-button" onClick={()=>updateConditionStatus(item.id,"approved")}>Approve</button>
                          <button className="outline-button" onClick={()=>updateConditionStatus(item.id,"rejected")}>Reject</button>
                          <button className="outline-button danger-action" onClick={()=>removeCondition(item.id)}>Delete</button>
                        </>}
                      </div>
                    </article>)}
                    {!deduplicatedConditions.some(item => conditionFilter==="deleted" ? item.deleted : !item.deleted && (conditionFilter==="all" || (item.status||"pending")===conditionFilter)) && <div className="empty-table">No conditions match this filter.</div>}
                  </div>
                  <p className="storage-note">Condition changes are saved in this browser for this analysis. The extracted source result remains unchanged on the server. Verify every important clause against the original tender.</p>
                </section>
              )}

              {result && activePage !== "Tender Management" && (
                <>
                  <section className="results-heading">
                    <div>
                      <div className="eyebrow">{String(result.status || "completed").replaceAll("_", " ").toUpperCase()}</div>
                      <h2>Analysis results</h2>
                      <p>Your uploaded tender pack has been processed.</p>
                    </div>
                    <span className="completed-pill"><CheckCircle2 size={15} /> {String(result.status || "completed").replaceAll("_", " ")}</span>
                  </section>

                  <section className="stats-grid">
                    <StatCard label="Total documents" value={summary.total_documents ?? documents.length} icon={FileText} detail={`${summary.processed_documents ?? documents.length} processed`} />
                    <StatCard label="Pump IDs identified" value={summary.unique_pump_ids ?? pumps.length} icon={Gauge} detail="Unique equipment IDs" />
                    <StatCard label="Requirements extracted" value={summary.total_requirements ?? 0} icon={ClipboardList} detail="Structured data points" />
                    <StatCard label="Need verification" value={summary.pumps_needing_review ?? 0} icon={AlertTriangle} detail="Pumps flagged for review" warning />
                  </section>

                  <section className="content-card" style={{ marginTop: 20, padding: 22 }}>
                    <div className="card-heading"><div><h3>Detected equipment</h3><p>Equipment is listed when a description or tag has supporting equipment context. Low-confidence and unidentified records need review.</p></div><span className="review-badge">{equipment.length} found</span></div>
                    {equipment.length ? <div className="pump-table-wrap"><table className="pump-table"><thead><tr><th>Equipment ID</th><th>Type</th><th>Description</th><th>Quantity</th><th>Technical requirements</th><th>Evidence confidence</th><th>Source</th><th>Review</th></tr></thead><tbody>{equipment.map((item, index) => { const source = (item.source_references || [])[0] || {}; return <tr key={`${item.equipment_type}-${item.equipment_id || index}`}><td>{item.equipment_id || "Not supplied"}</td><td>{item.equipment_type || "Other"}</td><td>{item.description || "—"}</td><td>{item.quantity ?? "—"}</td><td>{(item.requirements || []).length ? item.requirements.map((requirement, requirementIndex) => <div key={`${requirement.requirement}-${requirementIndex}`}><strong>{String(requirement.requirement || "Specification").replaceAll("_", " ")}: </strong>{formatValue(requirement.value)}{requirement.is_amended && <span className="amended-badge">Amended</span>}<small>{requirement.source?.filename || "Source unavailable"}{requirement.source?.location?.page_number ? ` · p.${requirement.source.location.page_number}` : requirement.source?.location?.sheet_name ? ` · ${requirement.source.location.sheet_name}, row ${requirement.source.location.row_number}` : ""} · {requirement.review_status || "unverified"}</small></div>) : "None extracted"}</td><td>{item.confidence_score ?? "—"}</td><td>{source.filename || "—"}{source.location?.page_number ? ` · p.${source.location.page_number}` : source.location?.sheet_name ? ` · ${source.location.sheet_name}, row ${source.location.row_number}` : ""}{source.filename && <button className="text-button" onClick={() => openSourceDocument(result.analysis_id, source.filename, source.location?.page_number)}>Open source</button>}</td><td>{item.needs_review ? "Needs review" : "Unverified"}</td></tr>; })}</tbody></table></div> : <div className="empty-table">No equipment was identified in this tender pack.</div>}
                  </section>

{activePage === "Reports" && (
                    <>
                      <style>{`@media print { body * { visibility: hidden !important; } .report-print-area, .report-print-area * { visibility: visible !important; } .report-print-area { position: absolute !important; left: 0 !important; top: 0 !important; width: 100% !important; padding: 18px !important; background: white !important; color: #111827 !important; } .report-actions, .sidebar, .topbar, .app-footer { display: none !important; } .report-print-area table { width: 100%; border-collapse: collapse; font-size: 9px; } .report-print-area th, .report-print-area td { border: 1px solid #cbd5e1; padding: 5px; text-align: left; vertical-align: top; } .report-print-area h2 { margin-top: 22px; font-size: 15px; page-break-after: avoid; } .report-print-area tr { page-break-inside: avoid; } }`}</style>
                      <section className="content-card" style={{ marginTop: 22, padding: 22 }}>
                        <div className="card-heading report-actions" style={{ marginBottom: 18, alignItems: "center" }}>
                          <div><h3>Export tender analysis</h3><p>Download a server-generated PDF or Excel workbook based on this saved analysis, or export the current review register as CSV.</p></div>
                          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                            <button className="outline-button" onClick={() => downloadServerReport("pdf")} disabled={Boolean(reportDownload)}><FileText size={15} /> {reportDownload === "pdf" ? "Preparing PDF..." : "Download PDF"}</button>
                            <button className="outline-button" onClick={() => downloadServerReport("excel")} disabled={Boolean(reportDownload)}><FileSpreadsheet size={15} /> {reportDownload === "excel" ? "Preparing Excel..." : "Download Excel"}</button>
                            <button className="outline-button" onClick={exportReportRegister} disabled={!reviewRows.length}><FileSpreadsheet size={15} /> Export Excel-compatible CSV</button>
                            <button className="primary-button" onClick={() => window.print()}><Printer size={15} /> Print / Save PDF</button>
                          </div>
                        </div>
                        {reportDownloadError && <div className="error-message" style={{ marginBottom: 14 }}><AlertCircle size={16} />{reportDownloadError}</div>}
                        <div className="report-print-area" style={{ padding: 8 }}>
                          <div style={{ borderBottom: "2px solid #1e293b", paddingBottom: 14, marginBottom: 18 }}>
                            <div style={{ fontSize: 11, letterSpacing: ".12em", fontWeight: 800, color: "#64748b" }}>TENDERIQ · ENGINEERING DOCUMENT INTELLIGENCE</div>
                            <h1 style={{ margin: "8px 0", fontSize: 26 }}>Tender Analysis Report</h1>
                            <p style={{ margin: 0, color: "#64748b", fontSize: 12 }}>Analysis ID: {analysisId || "Not available"} · Generated: {new Date().toLocaleString()}</p>
                          </div>
                          <h2>1. Executive summary</h2>
                          <p><strong>Documents:</strong> {summary.processed_documents ?? documents.length} processed · <strong>Pumps:</strong> {summary.unique_pump_ids ?? pumps.length} · <strong>Requirements:</strong> {reviewRows.length} · <strong>Amendments:</strong> {amendmentRows.length}</p>
                          <p><strong>Review progress:</strong> {reviewCounts.verified} verified · {reviewCounts.pending} pending · {reviewCounts.incorrect} incorrect · {reviewCounts.needs_review} needs review.</p>
                          <h2>2. Processed documents</h2>
                          <table><thead><tr><th>Document</th><th>Type</th><th>Status</th><th>Lines</th><th>Pump matches</th></tr></thead><tbody>{documents.map((doc, i) => <tr key={`doc-${i}`}><td>{doc.filename}</td><td>{doc.file_type || "—"}</td><td>{doc.status || "—"}</td><td>{doc.extracted_lines ?? "—"}</td><td>{doc.pump_matches ?? "—"}</td></tr>)}</tbody></table>
                          <h2>3. Pump-wise technical requirement register</h2>
                          <table><thead><tr><th>Pump</th><th>Requirement</th><th>Extracted value</th><th>Corrected value</th><th>Status</th><th>Evidence</th><th>Source / page</th></tr></thead><tbody>{reviewRows.map((row) => <tr key={`req-${row.key}`}><td>{row.pumpId}</td><td>{row.requirement.replaceAll("_", " ")}</td><td>{formatValue(row.value)}</td><td>{row.record.correctedValue || "—"}</td><td>{(row.record.status || "pending").replaceAll("_", " ")}</td><td>{row.evidence || "—"}</td><td>{row.source.filename || "—"}{row.source.location?.page_number ? ` · p.${row.source.location.page_number}` : ""}</td></tr>)}</tbody></table>
                          <h2>4. Amendment register</h2>
                          {amendmentRows.length ? <table><thead><tr><th>Pump</th><th>Requirement</th><th>Previous value(s)</th><th>Current value</th><th>Source / page</th></tr></thead><tbody>{amendmentRows.map((row) => <tr key={`amend-${row.id}`}><td>{row.pumpId}</td><td>{row.requirement}</td><td>{row.previousValues.map(formatValue).join(" / ") || "Not supplied"}</td><td>{formatValue(row.currentValue)}</td><td>{row.source.filename || "—"}{row.source.location?.page_number ? ` · p.${row.source.location.page_number}` : ""}</td></tr>)}</tbody></table> : <p>No amendment records returned by the extractor.</p>}
                          <h2>5. Outstanding review notes</h2>
                          <table><thead><tr><th>Pump</th><th>Requirement</th><th>Status</th><th>Corrected value</th><th>Comment</th></tr></thead><tbody>{reviewRows.filter((row) => row.record.status !== "verified" || row.record.comment || row.record.correctedValue).map((row) => <tr key={`note-${row.key}`}><td>{row.pumpId}</td><td>{row.requirement}</td><td>{(row.record.status || "pending").replaceAll("_", " ")}</td><td>{row.record.correctedValue || "—"}</td><td>{row.record.comment || "—"}</td></tr>)}</tbody></table>
                          <p style={{ marginTop: 20, fontSize: 10, color: "#64748b" }}>This report reflects extraction results and review entries saved in this browser. It is not a certification of technical compliance. Verify requirements against original tender documents before bid submission.</p>
                        </div>
                      </section>
                    </>
                  )}

                  {activePage === "Review Workflow" && (
                    <section className="content-card" style={{ marginTop: 22, padding: 22 }}>
                      <div className="card-heading" style={{ marginBottom: 18 }}>
                        <div><h3>Requirement verification register</h3><p>Compare each extracted value with its source, record corrections and add reviewer notes.</p></div>
                        <button className="outline-button" onClick={exportReviewRegister} disabled={!reviewRows.length}><Download size={15} /> Export CSV</button>
                      </div>
                      <div className="stats-grid" style={{ marginBottom: 18 }}>
                        <StatCard label="Pending" value={reviewCounts.pending} icon={Clock3} detail="Not reviewed yet" />
                        <StatCard label="Verified" value={reviewCounts.verified} icon={CheckCircle2} detail="Confirmed against source" />
                        <StatCard label="Incorrect" value={reviewCounts.incorrect} icon={AlertTriangle} detail="Correction required" warning />
                        <StatCard label="Needs review" value={reviewCounts.needs_review} icon={ClipboardCheck} detail="Further investigation" />
                      </div>
                      {reviewRows.length ? <div style={{ display: "grid", gap: 14 }}>
                        {reviewRows.map((row) => (
                          <article key={row.key} style={{ border: "1px solid #e2e8f0", borderRadius: 12, padding: 16, background: "#fff" }}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, flexWrap: "wrap", marginBottom: 12 }}>
                              <div><span className="pump-id">{row.pumpId}</span><strong style={{ marginLeft: 10, textTransform: "capitalize" }}>{row.requirement.replaceAll("_", " ")}</strong></div>
                              <span className={row.record.status === "verified" ? "verified-badge" : row.record.status === "pending" ? "review-badge" : "amended-badge"}>{(row.record.status || "pending").replaceAll("_", " ").toUpperCase()}</span>
                            </div>
                            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
                              <div style={{ background: "#f8fafc", border: "1px solid #e2e8f0", borderRadius: 9, padding: 12 }}><div style={{ fontSize: 11, fontWeight: 750, color: "#64748b", marginBottom: 6 }}>EXTRACTED VALUE</div><strong>{formatValue(row.value)}</strong></div>
                              <label style={{ display: "grid", gap: 6, fontSize: 12, fontWeight: 700, color: "#475569" }}>CORRECTED VALUE<input value={row.record.correctedValue || ""} onChange={(e) => updateReview(row.key, { correctedValue: e.target.value })} placeholder="Optional: enter corrected value" style={{ width: "100%", boxSizing: "border-box", padding: 10, border: "1px solid #cbd5e1", borderRadius: 8, font: "inherit", fontWeight: 500 }} /></label>
                            </div>
                            {row.evidence && <p style={{ color: "#64748b", fontSize: 13, margin: "10px 0" }}>Evidence: “{row.evidence}”</p>}
                            <div style={{ display: "grid", gridTemplateColumns: "minmax(170px, 230px) 1fr", gap: 12, marginTop: 12 }}>
                              <label style={{ display: "grid", gap: 6, fontSize: 12, fontWeight: 700, color: "#475569" }}>REVIEW STATUS<select value={row.record.status || "pending"} onChange={(e) => updateReview(row.key, { status: e.target.value })} style={{ padding: 10, border: "1px solid #cbd5e1", borderRadius: 8, background: "white", font: "inherit" }}><option value="pending">Pending</option><option value="verified">Verified</option><option value="incorrect">Incorrect</option><option value="needs_review">Needs review</option></select></label>
                              <label style={{ display: "grid", gap: 6, fontSize: 12, fontWeight: 700, color: "#475569" }}>REVIEWER COMMENT<textarea value={row.record.comment || ""} onChange={(e) => updateReview(row.key, { comment: e.target.value })} placeholder="Add a note about the source, correction or verification..." rows={2} style={{ width: "100%", boxSizing: "border-box", padding: 10, border: "1px solid #cbd5e1", borderRadius: 8, resize: "vertical", font: "inherit", fontWeight: 500 }} /></label>
                            </div>
                            <div style={{ marginTop: 10, fontSize: 12, color: "#64748b" }}>{row.source.filename ? <a href={buildSourceUrl(result.analysis_id, row.source.filename, row.source.location?.page_number)} target="_blank" rel="noreferrer" style={{ color: "#2563eb", textDecoration: "underline" }}>Open source: {row.source.filename}{row.source.location?.page_number ? ` · page ${row.source.location.page_number}` : ""}</a> : "Source document not provided"}{row.confidence ? ` · Extraction confidence: ${row.confidence}` : ""}</div>
                          </article>
                        ))}
                      </div> : <div className="empty-table" style={{ padding: 30 }}>No extracted requirements are available to review.</div>}
                      <p style={{ marginTop: 16, color: "#64748b", fontSize: 12 }}>Review decisions are saved in the TenderIQ SQLite database for this analysis. Each save is recorded in the review audit history.</p>{reviewSaveError && <div className="error-message" style={{ marginTop: 12 }}><AlertCircle size={16} />{reviewSaveError}</div>}{reviewLoadedFor !== analysisId && <p style={{ color: "#64748b", fontSize: 12 }}>Loading saved review records from the backend...</p>}
                    </section>
                  )}

                  {activePage === "Review History" && (
                    <section className="content-card" style={{ marginTop: 22, padding: 22 }}>
                      <div className="card-heading" style={{ marginBottom: 18 }}>
                        <div><h3>Review audit timeline</h3><p>Every saved review edit is listed newest first. This is an audit trail, not a list of unique requirements.</p></div>
                        <button className="outline-button" onClick={refreshReviewHistory} disabled={historyLoading}><RefreshCw size={15} /> Refresh</button>
                      </div>
                      {historyError && <div className="error-message" style={{ marginBottom: 14 }}><AlertCircle size={16} />{historyError}</div>}
                      {historyLoading ? <p style={{ color: "#64748b" }}>Loading audit history...</p> : reviewHistory.length ? (
                        <div style={{ display: "grid", gap: 12 }}>
                          {reviewHistory.map((entry, index) => {
                            const parts = String(entry.key || "").split("::");
                            const pumpId = parts[0] || "Unknown pump";
                            const requirement = (parts[1] || "Requirement").replaceAll("_", " ");
                            return <article key={`${entry.key}-${entry.changedAt}-${index}`} style={{ border: "1px solid #e2e8f0", borderRadius: 10, padding: 15, background: "#fff" }}>
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                                <div><span className="pump-id">{pumpId}</span><strong style={{ marginLeft: 10, textTransform: "capitalize" }}>{requirement}</strong></div>
                                <span className={entry.status === "verified" ? "verified-badge" : entry.status === "pending" ? "review-badge" : "amended-badge"}>{String(entry.status || "pending").replaceAll("_", " ").toUpperCase()}</span>
                              </div>
                              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 10, marginTop: 12 }}>
                                <div><small style={{ color: "#64748b", fontWeight: 700 }}>CORRECTED VALUE</small><div>{entry.correctedValue || "—"}</div></div>
                                <div><small style={{ color: "#64748b", fontWeight: 700 }}>SAVED AT</small><div>{entry.changedAt ? new Date(entry.changedAt).toLocaleString() : "Timestamp unavailable"}</div></div>
                              </div>
                              {entry.comment && <p style={{ margin: "10px 0 0", color: "#475569" }}>Comment: {entry.comment}</p>}
                            </article>;
                          })}
                        </div>
                      ) : <div className="empty-table" style={{ padding: 30 }}>No review changes have been saved for this analysis yet.</div>}
                      <p style={{ marginTop: 16, color: "#64748b", fontSize: 12 }}>The audit history is stored in the backend SQLite database. Reviewer identity is not captured yet because user accounts are not implemented.</p>
                    </section>
                  )}

                                    {activePage === "Amendment Tracker" && (
                    <section className="content-card" style={{ marginTop: 22, padding: 22 }}>
                      <div className="card-heading" style={{ marginBottom: 18 }}>
                        <div>
                          <h3>Amended requirements</h3>
                          <p>Only requirements marked as amended or containing superseded values are listed.</p>
                        </div>
                        <span className="small-count">{amendmentRows.length} changes</span>
                      </div>
                      {amendmentRows.length > 0 ? (
                        <div style={{ display: "grid", gap: 14 }}>
                          {amendmentRows.map((row) => (
                            <article key={row.id} style={{ border: "1px solid #e5e7eb", borderRadius: 12, padding: 16, background: "#fff" }}>
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap", marginBottom: 12 }}>
                                <div><span className="pump-id">{row.pumpId}</span><strong style={{ marginLeft: 10, textTransform: "capitalize" }}>{row.requirement.replaceAll("_", " ")}</strong></div>
                                <span className="amended-badge">Amended</span>
                              </div>
                              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 12 }}>
                                <div style={{ background: "#fff7ed", border: "1px solid #fed7aa", borderRadius: 9, padding: 12 }}>
                                  <div style={{ color: "#9a3412", fontSize: 11, fontWeight: 750, letterSpacing: ".06em", marginBottom: 6 }}>PREVIOUS VALUE</div>
                                  <strong style={{ color: "#7c2d12" }}>{row.previousValues.length ? row.previousValues.map(formatValue).join(" / ") : "Not supplied by extractor"}</strong>
                                </div>
                                <div style={{ background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 9, padding: 12 }}>
                                  <div style={{ color: "#166534", fontSize: 11, fontWeight: 750, letterSpacing: ".06em", marginBottom: 6 }}>CURRENT EXTRACTED VALUE</div>
                                  <strong style={{ color: "#14532d" }}>{formatValue(row.currentValue)}</strong>
                                </div>
                              </div>
                              {row.evidence && <p style={{ margin: "12px 0 8px", color: "#475569", fontSize: 13 }}>“{row.evidence}”</p>}
                              <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center", fontSize: 12, color: "#64748b" }}>
                                {row.source.filename ? <a href={buildSourceUrl(result.analysis_id, row.source.filename, row.source.location?.page_number)} target="_blank" rel="noreferrer" style={{ color: "#2563eb", textDecoration: "underline", textUnderlineOffset: 3 }}>Open source: {row.source.filename}{row.source.location?.page_number ? ` · page ${row.source.location.page_number}` : ""}</a> : <span>Source document not available</span>}
                              </div>
                            </article>
                          ))}
                        </div>
                      ) : (
                        <div className="empty-table" style={{ padding: 30 }}>No amendment records were returned by the current analysis. Reanalyse the tender pack if you have added corrigenda or revised documents.</div>
                      )}
                      <p style={{ marginTop: 16, color: "#64748b", fontSize: 12 }}>Important: this view displays amendment metadata returned by the extraction engine. Verify every change against the linked source document before bid submission.</p>
                    </section>
                  )}

                  {activePage !== "Pump Requirements" && activePage !== "Tender Conditions" && activePage !== "Amendment Tracker" && activePage !== "Review Workflow" && (
                    <section className="results-grid">
                      <div className="content-card document-card">
                        <div className="card-heading">
                          <div><h3>Processed documents</h3><p>Files included in this analysis</p></div>
                          <span className="small-count">{documents.length} files</span>
                        </div>
                        {documents.length ? documents.map((doc, i) => {
                          const FileIcon = getFileIcon(doc.filename);
                          return (
                            <div className="document-row" key={`${doc.filename}-${i}`}>
                              <div className="document-icon"><FileIcon size={18} /></div>
                              <div className="document-info">
                                <a
                                  href={buildSourceUrl(result.analysis_id, doc.filename)}
                                  target="_blank"
                                  rel="noreferrer"
                                  title={`Open ${doc.filename}`}
                                  style={{ color: "inherit", fontWeight: 650, textDecoration: "underline", textUnderlineOffset: 3, overflowWrap: "anywhere" }}
                                  onClick={(e) => e.stopPropagation()}
                                >{doc.filename}</a>
                                <span>{doc.file_type || "Document"} · {doc.extracted_lines ?? 0} extracted lines · OCR {doc.ocr_status || "not needed"}{doc.ocr_pages_processed ? ` · ${doc.ocr_pages_processed} pages OCR'd` : ""}{doc.ocr_pages_failed ? ` · ${doc.ocr_pages_failed} OCR failures` : ""}{doc.pages_requiring_review?.length ? ` · review pages ${doc.pages_requiring_review.join(", ")}` : ""}</span>
                              </div>
                              <span className={`document-status ${doc.status === "completed" ? "success" : "failed"}`}>
                                {doc.status === "completed" ? <CheckCircle2 size={14} /> : <AlertCircle size={14} />}
                                {doc.status || "Processed"}
                              </span>
                            </div>
                          );
                        }) : <p className="muted-text">No processed document details returned.</p>}
                      </div>

                      <div className="content-card insights-card">
                        <div className="card-heading"><div><h3>Review overview</h3><p>Extraction verification status</p></div><Activity size={19} className="card-heading-icon" /></div>
                        <div className="review-number">{summary.pumps_needing_review ?? 0}<span> / {summary.total_pumps ?? pumps.length}</span></div>
                        <p className="review-caption">Pumps marked for verification</p>
                        <div className="review-track"><div style={{ width: `${(summary.total_pumps ?? pumps.length) ? ((summary.pumps_needing_review ?? 0) / (summary.total_pumps ?? pumps.length)) * 100 : 0}%` }} /></div>
                        <div className="review-legend"><span><i className="legend-warning" /> Needs review</span><span><i className="legend-success" /> No review flag</span></div>
                        <div className="insight-note"><AlertTriangle size={16} /><span>Review flagged specifications against the original tender before making a bid decision.</span></div>
                      </div>
                    </section>
                  )}

                  {activePage !== "Amendment Tracker" && <section className="content-card pump-card">
                    <div className="card-heading pump-card-heading">
                      <div><h3>Pump requirement register</h3><p>Extracted specifications grouped by pump ID</p></div>
                      <button className="outline-button" onClick={() => setActivePage("Pump Requirements")}>View all pumps <ArrowUpRight size={15} /></button>
                    </div>
                    <div className="table-toolbar">
                      <div className="search-box"><Search size={16} /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search pump ID or requirement..." /></div>
                      <div className="filter-box"><Filter size={15} /><select value={reviewFilter} onChange={(e) => setReviewFilter(e.target.value)}><option value="all">All pumps</option><option value="review">Needs review</option><option value="verified">No review flag</option></select></div>
                    </div>
                    {filteredPumps.length ? (
                      <div className="pump-table-wrap">
                        <table className="pump-table">
                          <thead><tr><th>PUMP ID</th><th>REQUIREMENTS</th><th>REVIEW STATUS</th><th></th></tr></thead>
                          <tbody>
                            {filteredPumps.map((pump) => (
                              <tr key={pump.pump_id} onClick={() => setSelectedPump(pump.pump_id)}>
                                <td><strong className="pump-id">{pump.pump_id}</strong></td>
                                <td><span className="requirement-count">{pump.requirement_count ?? pump.requirements?.length ?? 0} extracted</span></td>
                                <td>{pump.needs_review ? <span className="review-badge"><AlertTriangle size={13} /> Needs review</span> : <span className="verified-badge"><CheckCircle2 size={13} /> No review flag</span>}</td>
                                <td><button className="table-arrow" aria-label={`View ${pump.pump_id}`}><ChevronRight size={18} /></button></td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : <div className="empty-table">No pumps match your search or filter.</div>}
                  </section>}
                </>
              )}

              {!result && !loading && activePage !== "Documents" && activePage !== "Pump Requirements" && activePage !== "Tender Conditions" && activePage !== "Amendment Tracker" && activePage !== "Review Workflow" && activePage !== "Review History" && activePage !== "Reports" && (
                <section className="welcome-grid">
                  <div className="welcome-card">
                    <div className="welcome-icon"><FileCheck2 size={21} /></div>
                    <h3>From tender files to structured data</h3>
                    <p>Upload the tender notice, technical specifications, BOQ, drawings and corrigenda together. TenderIQ will process the documents and organise detected pump requirements.</p>
                  </div>
                  <div className="workflow-card">
                    <h3>How it works</h3>
                    <div className="workflow-step"><span>01</span><div><strong>Upload documents</strong><p>Add PDF, Excel and image files.</p></div></div>
                    <div className="workflow-step"><span>02</span><div><strong>Analyse tender</strong><p>Extract text and identify pump IDs.</p></div></div>
                    <div className="workflow-step"><span>03</span><div><strong>Review requirements</strong><p>Inspect values, evidence and amendments.</p></div></div>
                  </div>
                </section>
              )}

              {activePage === "Documents" && result && (
                <div className="content-card document-detail-card">
                  <div className="card-heading"><div><h3>Document processing details</h3><p>Extraction status for each uploaded file</p></div></div>
                  {documents.map((doc, i) => (
                    <div className="document-row" key={`${doc.filename}-${i}`}>
                      <div className="document-icon"><FileText size={18} /></div>
                      <div className="document-info"><a href={buildSourceUrl(result.analysis_id, doc.filename)} target="_blank" rel="noreferrer" style={{ color: "inherit", fontWeight: 650, textDecoration: "underline", textUnderlineOffset: 3, overflowWrap: "anywhere" }}>{doc.filename}</a><span>{doc.file_type} · {doc.extracted_lines ?? 0} extracted lines · {doc.pump_matches ?? 0} pump matches</span></div>
                      <span className={`document-status ${doc.status === "completed" ? "success" : "failed"}`}>{doc.status === "completed" ? <CheckCircle2 size={14} /> : <AlertCircle size={14} />} {doc.status}</span>
                      <div className="document-info"><span>OCR: {doc.ocr_status || "not needed"} · processed {doc.ocr_pages_processed || 0} page(s) · failed {doc.ocr_pages_failed || 0}{doc.pages_requiring_review?.length ? ` · review page(s) ${doc.pages_requiring_review.join(", ")}` : ""}</span>{doc.ocr_error && <span>{doc.ocr_error}</span>}</div>
                    </div>
                  ))}
                  {(result.documents?.failed || []).length > 0 && <div className="failed-list"><strong>Failed documents</strong>{result.documents.failed.map((doc, i) => <p key={i}>{doc.filename || doc.name || "Unknown file"}: {doc.error || doc.message || "Processing failed"}</p>)}</div>}
                </div>
              )}

              {activePage === "Pump Requirements" && !result && (
                <div className="empty-page">
                  <div className="empty-icon"><Gauge size={25} /></div>
                  <h2>No analysis available</h2>
                  <p>Upload tender documents and run an analysis to see pump requirements here.</p>
                  <button className="primary-button" onClick={() => setActivePage("Overview")}>Go to upload</button>
                </div>
              )}

              {(activePage === "Tender Conditions" || activePage === "Amendment Tracker" || activePage === "Review Workflow" || activePage === "Review History" || activePage === "Reports") && !result && (
                <div className="empty-page">
                  <div className="empty-icon">{activePage === "Tender Conditions" ? <ClipboardList size={25} /> : activePage === "Review Workflow" ? <ClipboardCheck size={25} /> : activePage === "Review History" ? <History size={25} /> : activePage === "Reports" ? <FileCheck2 size={25} /> : <GitCompareArrows size={25} />}</div>
                  <h2>No analysis available</h2>
                  <p>{activePage === "Tender Conditions" ? "Analyse a tender pack to view detected eligibility, deadlines, deposits and commercial condition excerpts." : activePage === "Review Workflow" ? "Analyse a tender pack to review extracted pump requirements." : activePage === "Review History" ? "Analyse a tender pack to view its saved review audit history." : activePage === "Reports" ? "Analyse a tender pack to generate its report and requirement register." : "Analyse a tender pack containing its original specifications and corrigenda to view amendment comparisons."}</p>
                  <button className="primary-button" onClick={() => setActivePage("Overview")}>Go to upload</button>
                </div>
              )}
            </>
          )}
        </div>

        <footer className="app-footer"><span>TenderIQ <span className="footer-separator">/</span> Tender Intelligence Platform</span><span>Engineering document analysis</span></footer>
      </main>

      {mobileMenu && <button className="mobile-overlay" onClick={() => setMobileMenu(false)} aria-label="Close navigation" />}

      {activePump && (
        <div className="modal-backdrop" onClick={() => setSelectedPump(null)}>
          <section className="pump-modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div><div className="eyebrow">PUMP SPECIFICATION</div><h2>{activePump.pump_id}</h2><p>{activePump.requirement_count ?? activePump.requirements?.length ?? 0} extracted requirements</p></div>
              <button className="icon-button" onClick={() => setSelectedPump(null)} aria-label="Close details"><X size={20} /></button>
            </div>
            {activePump.needs_review && <div className="modal-warning"><AlertTriangle size={16} /> This pump has requirements that need verification.</div>}
            <div className="requirement-list">
              {(activePump.requirements || []).map((req, index) => (
                <div className="requirement-item" key={`${req.requirement}-${index}`}>
                  <div className="requirement-topline">
                    <strong>{(req.requirement || "Requirement").replaceAll("_", " ")}</strong>
                    {req.is_amended && <span className="amended-badge">Amended</span>}
                  </div>
                  <div className="requirement-value">{formatValue(req.value)}</div>
                  {req.evidence_text && <div className="evidence-text">“{req.evidence_text}”</div>}
                  <div className="requirement-meta">
                    {req.source?.filename ? (
                      <a
                        href={buildSourceUrl(result?.analysis_id, req.source.filename, req.source.location?.page_number)}
                        target="_blank"
                        rel="noreferrer"
                        style={{ display: "inline-flex", alignItems: "center", gap: 5, color: "#2563eb", textDecoration: "underline", textUnderlineOffset: 3, overflowWrap: "anywhere" }}
                        title="Open original source document"
                      >
                        <FileText size={13} /> {req.source.filename}
                      </a>
                    ) : <span><FileText size={13} /> Source not provided</span>}
                    {req.source?.location_description && <span>{req.source.location_description}</span>}
                    {req.confidence && <span>Confidence: {req.confidence}</span>}
                  </div>
                  {req.superseded_values?.length > 0 && <div className="superseded-values"><Clock3 size={13} /> Previous value: {req.superseded_values.map(formatValue).join(", ")}</div>}
                </div>
              ))}
              {!activePump.requirements?.length && <p className="muted-text">No technical requirements were returned for this pump.</p>}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}

function StatCard({ label, value, icon: Icon, detail, warning }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon ${warning ? "warning-icon" : ""}`}><Icon size={19} /></div>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      <div className="stat-detail">{warning ? <AlertTriangle size={13} /> : <ArrowUpRight size={13} />}{detail}</div>
    </div>
  );
}

export default App;
