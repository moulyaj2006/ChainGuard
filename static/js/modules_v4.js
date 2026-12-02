/**
 * ChainGuard Extended Modules Controller (v4.0)
 * Handles:
 * 1. Advanced Report Generator
 * 2. Schema Evolution Tracker
 * 3. Database Backup & Restore
 * 4. Smart Alert Center
 * 5. Query Performance Monitor
 * 6. Database Dependency Mapper
 */

document.addEventListener("DOMContentLoaded", () => {
    const toast = (msg, type = "info") => {
        if (window.chainGuardShowToast) window.chainGuardShowToast(msg, type);
    };

    const esc = (str) => {
        if (str === null || str === undefined) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    };

    // Back to Dashboard buttons on all new modules
    document.querySelectorAll(".btn-back-dashboard").forEach((btn) => {
        btn.addEventListener("click", () => {
            if (window.chainGuardSwitchView) window.chainGuardSwitchView("view-dashboard");
        });
    });

    async function fetchSqliteConnections() {
        let conns = window.chainGuardGetConnections ? window.chainGuardGetConnections() : [];
        if (!conns || conns.length === 0) {
            try {
                const res = await fetch("/api/connections");
                const data = await res.json();
                conns = data.connections || [];
            } catch {
                conns = [];
            }
        }
        return conns.filter((c) => (c.db_type || "sqlite").toLowerCase() === "sqlite");
    }

    // ===================================================================
    // 1. ADVANCED REPORT GENERATOR
    // ===================================================================
    const advType = document.getElementById("adv-rep-type");
    const advDb = document.getElementById("adv-rep-db");
    const advDateFrom = document.getElementById("adv-rep-date-from");
    const advDateTo = document.getElementById("adv-rep-date-to");
    const advApplyBtn = document.getElementById("adv-rep-apply-filters");
    const advResetBtn = document.getElementById("adv-rep-reset-filters");
    const advCsvBtn = document.getElementById("adv-rep-download-csv");
    const advPdfBtn = document.getElementById("adv-rep-download-pdf");
    const advTableBody = document.querySelector("#table-adv-reports tbody");
    const advDetailPanel = document.getElementById("adv-rep-detail-panel");
    let activeReportAuditId = null;

    function buildReportFilterQuery() {
        const params = new URLSearchParams();
        if (advType && advType.value && advType.value !== "all") params.set("report_type", advType.value);
        if (advDb && advDb.value && advDb.value !== "all") params.set("database", advDb.value);
        if (advDateFrom && advDateFrom.value) params.set("date_from", advDateFrom.value);
        if (advDateTo && advDateTo.value) params.set("date_to", advDateTo.value);
        return params.toString();
    }

    async function loadAdvancedReports() {
        if (!advTableBody) return;
        advTableBody.innerHTML = `<tr><td colspan="9" class="text-center py-4"><span class="spinner-sm"></span> Loading reports...</td></tr>`;
        try {
            const qs = buildReportFilterQuery();
            const res = await fetch(`/api/reports/advanced${qs ? "?" + qs : ""}`);
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message || "Failed to load reports");

            const agg = data.aggregate || {};
            document.getElementById("adv-kpi-total").textContent = agg.total_reports ?? 0;
            document.getElementById("adv-kpi-consistency").textContent = agg.consistency_reports ?? 0;
            document.getElementById("adv-kpi-quality").textContent = agg.quality_reports ?? 0;
            document.getElementById("adv-kpi-avg-score").textContent = `${Number(agg.avg_score ?? 100).toFixed(1)}%`;
            document.getElementById("adv-kpi-records").textContent = agg.total_records_checked ?? 0;
            document.getElementById("adv-kpi-issues").textContent = agg.total_issues_detected ?? 0;

            if (advDb && data.database_options) {
                const prev = advDb.value || "all";
                advDb.innerHTML =
                    `<option value="all">All Databases</option>` +
                    data.database_options.map((d) => `<option value="${esc(d)}">${esc(d)}</option>`).join("");
                if ([...advDb.options].some((o) => o.value === prev)) advDb.value = prev;
            }

            const reports = data.reports || [];
            if (reports.length === 0) {
                advTableBody.innerHTML = `<tr><td colspan="9" class="text-center py-4 text-muted">No reports match the selected filters. Run a consistency or data quality check first.</td></tr>`;
                return;
            }

            advTableBody.innerHTML = reports
                .map((r) => {
                    const typeBadge =
                        r.report_type === "data_quality"
                            ? `<span class="badge-status-pill badge-purple">Data Quality</span>`
                            : `<span class="badge-status-pill badge-primary">Consistency</span>`;
                    const stBadge =
                        r.monitoring_status === "HEALTHY"
                            ? "badge-success"
                            : r.monitoring_status === "WARNING"
                            ? "badge-warning"
                            : "badge-danger";
                    return `
                        <tr>
                            <td><code>#${r.audit_id}</code></td>
                            <td>${typeBadge}</td>
                            <td>
                                <div><strong>${esc(r.source_database)}</strong> <code>${esc(r.source_table)}</code></div>
                                <div class="text-xs text-muted">&rarr; ${esc(r.target_database)} <code>${esc(r.target_table)}</code></div>
                            </td>
                            <td><strong>${r.total_records_checked}</strong></td>
                            <td class="font-monospace text-xs">
                                <span class="text-success">${r.matching_records}</span> /
                                <span class="text-danger">${r.missing_records}</span> /
                                <span class="text-warning">${r.extra_records}</span> /
                                <span class="text-purple">${r.duplicate_records}</span> /
                                <span class="text-danger">${r.mismatched_records}</span>
                            </td>
                            <td><strong>${Number(r.consistency_score).toFixed(1)}%</strong></td>
                            <td><span class="badge-status-pill ${stBadge}">${esc(r.monitoring_status)}</span></td>
                            <td><span class="audit-timestamp">${esc(r.timestamp)}</span></td>
                            <td>
                                <div class="d-flex gap-1">
                                    <button class="btn btn-xs btn-outline-secondary btn-adv-inspect" data-id="${r.audit_id}">Inspect</button>
                                    <a href="/api/reports/advanced/export/csv?audit_id=${r.audit_id}" class="btn btn-xs btn-outline-primary">CSV</a>
                                    <a href="/api/reports/advanced/export/pdf?audit_id=${r.audit_id}" class="btn btn-xs btn-primary">PDF</a>
                                </div>
                            </td>
                        </tr>
                    `;
                })
                .join("");

            advTableBody.querySelectorAll(".btn-adv-inspect").forEach((b) => {
                b.addEventListener("click", () => inspectAdvancedReport(b.dataset.id));
            });
        } catch (err) {
            advTableBody.innerHTML = `<tr><td colspan="9" class="text-center py-4 text-danger">${esc(err.message)}</td></tr>`;
        }
    }

    async function inspectAdvancedReport(auditId) {
        if (!advDetailPanel) return;
        activeReportAuditId = auditId;
        try {
            const res = await fetch(`/api/reports/advanced/${auditId}`);
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            const r = data.report;

            advDetailPanel.classList.remove("d-none");
            document.getElementById("adv-detail-title").textContent = `Report #${r.audit_id}: ${r.name}`;
            document.getElementById("adv-detail-subtitle").textContent =
                `Source: ${r.source_database} (${r.source_table}) | Target: ${r.target_database} (${r.target_table}) | Timestamp: ${r.timestamp} | Status: ${r.monitoring_status}`;

            document.getElementById("adv-detail-metrics").innerHTML = `
                <div class="summary-stat-box"><span class="stat-lbl">Checked</span><span class="stat-val">${r.total_records_checked}</span></div>
                <div class="summary-stat-box"><span class="stat-lbl">Matching</span><span class="stat-val text-success">${r.matching_records}</span></div>
                <div class="summary-stat-box"><span class="stat-lbl">Missing</span><span class="stat-val text-danger">${r.missing_records}</span></div>
                <div class="summary-stat-box"><span class="stat-lbl">Extra</span><span class="stat-val text-warning">${r.extra_records}</span></div>
                <div class="summary-stat-box"><span class="stat-lbl">Duplicates</span><span class="stat-val text-purple">${r.duplicate_records}</span></div>
                <div class="summary-stat-box"><span class="stat-lbl">Mismatches</span><span class="stat-val text-danger">${r.mismatched_records}</span></div>
                <div class="summary-stat-box"><span class="stat-lbl">Score</span><span class="stat-val text-primary">${Number(r.consistency_score).toFixed(1)}%</span></div>
            `;

            const tbody = document.querySelector("#table-adv-detail-issues tbody");
            const issues = r.issues || [];
            if (issues.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-success">Zero issues recorded for this report.</td></tr>`;
            } else {
                tbody.innerHTML = issues
                    .map(
                        (iss) => `
                        <tr>
                            <td><code>#${iss.id}</code></td>
                            <td><strong>${esc(iss.type)}</strong></td>
                            <td><span class="badge-status-pill ${iss.severity === "CRITICAL" ? "badge-danger" : "badge-warning"}">${esc(iss.severity)}</span></td>
                            <td><code>${esc(iss.table_name)}</code></td>
                            <td><code>${esc(iss.record_id)}</code></td>
                            <td>${esc(iss.description)}</td>
                            <td><span class="audit-timestamp">${esc(iss.created_at)}</span></td>
                        </tr>
                    `
                    )
                    .join("");
            }
            advDetailPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
        } catch (err) {
            toast(`Failed to inspect report: ${err.message}`, "danger");
        }
    }

    if (advApplyBtn) advApplyBtn.addEventListener("click", loadAdvancedReports);
    if (advResetBtn) {
        advResetBtn.addEventListener("click", () => {
            if (advType) advType.value = "all";
            if (advDb) advDb.value = "all";
            if (advDateFrom) advDateFrom.value = "";
            if (advDateTo) advDateTo.value = "";
            loadAdvancedReports();
        });
    }
    if (advCsvBtn) {
        advCsvBtn.addEventListener("click", () => {
            const qs = buildReportFilterQuery();
            window.location.href = `/api/reports/advanced/export/csv${qs ? "?" + qs : ""}`;
        });
    }
    if (advPdfBtn) {
        advPdfBtn.addEventListener("click", () => {
            const qs = buildReportFilterQuery();
            window.location.href = `/api/reports/advanced/export/pdf${qs ? "?" + qs : ""}`;
        });
    }
    document.getElementById("adv-detail-csv-btn")?.addEventListener("click", () => {
        if (activeReportAuditId) window.location.href = `/api/reports/advanced/export/csv?audit_id=${activeReportAuditId}`;
    });
    document.getElementById("adv-detail-pdf-btn")?.addEventListener("click", () => {
        if (activeReportAuditId) window.location.href = `/api/reports/advanced/export/pdf?audit_id=${activeReportAuditId}`;
    });

    // ===================================================================
    // 2. SCHEMA EVOLUTION TRACKER
    // ===================================================================
    const schemaDbSelect = document.getElementById("schema-db-select");
    const schemaLabelInput = document.getElementById("schema-snapshot-label");
    const btnCaptureSnap = document.getElementById("btn-capture-snapshot");
    const btnCompareLive = document.getElementById("btn-compare-live");
    const schemaPrevSnap = document.getElementById("schema-prev-snap");
    const schemaCurrSnap = document.getElementById("schema-curr-snap");
    const btnComparePair = document.getElementById("btn-compare-snapshots");

    async function initSchemaTrackerView() {
        const conns = await fetchSqliteConnections();
        if (schemaDbSelect) {
            const cur = schemaDbSelect.value;
            schemaDbSelect.innerHTML =
                `<option value="">Select SQLite database...</option>` +
                conns.map((c) => `<option value="${c.id}">${esc(c.name)} (${esc(c.database_name)})</option>`).join("");
            if (cur && [...schemaDbSelect.options].some((o) => o.value === cur)) schemaDbSelect.value = cur;
            else if (conns.length > 0) schemaDbSelect.value = String(conns[0].id);
        }
        await refreshSchemaTrackerData();
    }

    async function refreshSchemaTrackerData() {
        const connId = schemaDbSelect?.value;
        if (!connId) return;
        try {
            const [snapsRes, changesRes, cmpRes] = await Promise.all([
                fetch(`/api/schema-tracker/snapshots?connection_id=${connId}`),
                fetch(`/api/schema-tracker/changes?connection_id=${connId}`),
                fetch(`/api/schema-tracker/compare?connection_id=${connId}`),
            ]);
            const snapsData = await snapsRes.json();
            const changesData = await changesRes.json();
            const cmpData = await cmpRes.json();

            const snapshots = snapsData.snapshots || [];
            renderSchemaSnapshotsTable(snapshots);
            populateSnapshotCompareSelectors(snapshots);
            renderSchemaChangesTable(changesData.changes || []);

            if (cmpData.status === "success") {
                renderSchemaComparison(cmpData.comparison);
            } else {
                toast(cmpData.message || "Schema comparison failed", "danger");
            }
        } catch (err) {
            toast(`Schema tracker error: ${err.message}`, "danger");
        }
    }

    function populateSnapshotCompareSelectors(snapshots) {
        if (!schemaPrevSnap || !schemaCurrSnap) return;
        if (snapshots.length === 0) {
            schemaPrevSnap.innerHTML = `<option value="">No snapshots</option>`;
            schemaCurrSnap.innerHTML = `<option value="">No snapshots</option>`;
            return;
        }
        const opts = snapshots.map((s) => `<option value="${s.id}">#${s.id} - ${esc(s.snapshot_label || s.created_at)}</option>`).join("");
        schemaPrevSnap.innerHTML = opts;
        schemaCurrSnap.innerHTML = opts;
        if (snapshots.length >= 2) {
            schemaCurrSnap.value = String(snapshots[0].id);
            schemaPrevSnap.value = String(snapshots[1].id);
        }
    }

    function renderSchemaSnapshotsTable(snapshots) {
        const tbody = document.querySelector("#table-schema-snapshots tbody");
        if (!tbody) return;
        if (snapshots.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-muted">No snapshots captured for this database yet. Click "Capture Snapshot" to save a baseline.</td></tr>`;
            return;
        }
        tbody.innerHTML = snapshots
            .map(
                (s) => `
                <tr>
                    <td><code>#${s.id}</code></td>
                    <td><strong>${esc(s.database_name)}</strong></td>
                    <td>${esc(s.snapshot_label || "--")}</td>
                    <td>${s.table_count} tables</td>
                    <td><code class="text-xs">${esc((s.schema_hash || "").slice(0, 14))}...</code></td>
                    <td><span class="audit-timestamp">${esc(s.created_at)}</span></td>
                </tr>
            `
            )
            .join("");
    }

    function renderSchemaChangesTable(changes) {
        const tbody = document.querySelector("#table-schema-changes tbody");
        if (!tbody) return;
        if (changes.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No schema changes detected across saved snapshots.</td></tr>`;
            return;
        }
        tbody.innerHTML = changes
            .map((ch) => {
                const sevCls = ch.severity === "CRITICAL" ? "badge-danger" : ch.severity === "WARNING" ? "badge-warning" : "badge-info-pill";
                return `
                    <tr>
                        <td><span class="audit-timestamp">${esc(ch.detected_at)}</span></td>
                        <td><span class="badge-status-pill badge-neutral">${esc(ch.change_type)}</span></td>
                        <td><span class="badge-status-pill ${sevCls}">${esc(ch.severity)}</span></td>
                        <td><code>${esc(ch.table_name)}</code></td>
                        <td><code>${esc(ch.column_name || "--")}</code></td>
                        <td><span class="text-xs text-muted">${esc(ch.old_value || "--")}</span></td>
                        <td><span class="text-xs font-weight-bold">${esc(ch.new_value || "--")}</span></td>
                    </tr>
                `;
            })
            .join("");
    }

    function renderSchemaPane(tablesObj, changeSet, side) {
        const names = Object.keys(tablesObj || {}).sort();
        if (names.length === 0) {
            return `<div class="text-muted text-center py-4">No baseline tables available. Capture a snapshot first.</div>`;
        }
        return names
            .map((tname) => {
                const tbl = tablesObj[tname];
                const isAdded = side === "curr" && changeSet.some((c) => c.change_type === "TABLE_ADDED" && c.table_name === tname);
                const isRemoved = side === "prev" && changeSet.some((c) => c.change_type === "TABLE_REMOVED" && c.table_name === tname);
                const cardCls = isAdded ? "diff-added" : isRemoved ? "diff-removed" : "";
                const cols = Object.values(tbl.columns || {});
                const colHtml = cols
                    .map((c) => {
                        let cCls = "";
                        if (side === "curr" && changeSet.some((x) => x.change_type === "COLUMN_ADDED" && x.table_name === tname && x.column_name === c.name)) cCls = "col-added";
                        if (side === "prev" && changeSet.some((x) => x.change_type === "COLUMN_REMOVED" && x.table_name === tname && x.column_name === c.name)) cCls = "col-removed";
                        if (changeSet.some((x) => (x.change_type === "COLUMN_TYPE_CHANGED" || x.change_type === "COLUMN_CONSTRAINT_CHANGED") && x.table_name === tname && x.column_name === c.name)) cCls = "col-changed";

                        const flags = [
                            c.pk ? "PK" : "",
                            c.notnull ? "NOT NULL" : "",
                            c.unique ? "UNIQUE" : "",
                        ]
                            .filter(Boolean)
                            .join(" ");
                        return `
                            <li class="schema-col-item ${cCls}">
                                <span><code>${esc(c.name)}</code></span>
                                <span class="text-xs text-muted">${esc(c.type)} ${flags ? `(${esc(flags)})` : ""}</span>
                            </li>
                        `;
                    })
                    .join("");

                return `
                    <div class="schema-table-card ${cardCls}">
                        <div class="schema-table-title">
                            <span><code>${esc(tname)}</code></span>
                            <span class="text-xs text-muted">${cols.length} cols${tbl.foreign_keys?.length ? ` · ${tbl.foreign_keys.length} FK` : ""}</span>
                        </div>
                        <ul class="schema-col-list">${colHtml}</ul>
                    </div>
                `;
            })
            .join("");
    }

    function renderSchemaComparison(cmp) {
        const changes = cmp.changes || [];
        document.getElementById("schema-compare-subtitle").textContent = `${cmp.previous_label} vs ${cmp.current_label}`;
        document.getElementById("schema-prev-pane-title").textContent = `Previous: ${cmp.previous_label}`;
        document.getElementById("schema-curr-pane-title").textContent = `Current: ${cmp.current_label}`;

        const badgesEl = document.getElementById("schema-diff-badges");
        if (cmp.mode === "no_baseline") {
            badgesEl.innerHTML = `<span class="badge-status-pill badge-info-pill">No baseline snapshot yet — click "Capture Snapshot" to start tracking</span>`;
        } else if (changes.length === 0) {
            badgesEl.innerHTML = `<span class="badge-status-pill badge-success">No Schema Drift Detected (Schemas Identical)</span>`;
        } else {
            badgesEl.innerHTML = changes
                .map((c) => {
                    const cls = c.severity === "CRITICAL" ? "badge-danger" : c.severity === "WARNING" ? "badge-warning" : "badge-info-pill";
                    return `<span class="badge-status-pill ${cls}">${esc(c.change_type)}: ${esc(c.table_name)}${c.column_name ? "." + esc(c.column_name) : ""}</span>`;
                })
                .join("");
        }

        document.getElementById("schema-prev-pane-body").innerHTML = renderSchemaPane(cmp.previous_tables, changes, "prev");
        document.getElementById("schema-curr-pane-body").innerHTML = renderSchemaPane(cmp.current_tables, changes, "curr");
    }

    schemaDbSelect?.addEventListener("change", refreshSchemaTrackerData);

    btnCaptureSnap?.addEventListener("click", async () => {
        const connId = schemaDbSelect?.value;
        if (!connId) return toast("Select a database first.", "warning");
        btnCaptureSnap.disabled = true;
        try {
            const res = await fetch("/api/schema-tracker/snapshot", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ connection_id: Number(connId), label: schemaLabelInput?.value.trim() || null }),
            });
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            const snap = data.snapshot;
            if (schemaLabelInput) schemaLabelInput.value = "";
            if (snap.is_baseline) {
                toast("Baseline schema snapshot captured!", "success");
            } else if (snap.changes_detected > 0) {
                toast(`Snapshot captured! Detected ${snap.changes_detected} schema change(s) and raised alert.`, "warning");
                loadSmartAlertsBadge();
            } else {
                toast("Snapshot captured — no schema changes since previous snapshot.", "success");
            }
            await refreshSchemaTrackerData();
        } catch (err) {
            toast(`Snapshot failed: ${err.message}`, "danger");
        } finally {
            btnCaptureSnap.disabled = false;
        }
    });

    btnCompareLive?.addEventListener("click", refreshSchemaTrackerData);

    btnComparePair?.addEventListener("click", async () => {
        const connId = schemaDbSelect?.value;
        const prevId = schemaPrevSnap?.value;
        const currId = schemaCurrSnap?.value;
        if (!connId || !prevId || !currId) return toast("Select two snapshots to compare.", "warning");
        try {
            const res = await fetch(`/api/schema-tracker/compare?connection_id=${connId}&prev_id=${prevId}&curr_id=${currId}`);
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            renderSchemaComparison(data.comparison);
        } catch (err) {
            toast(`Comparison error: ${err.message}`, "danger");
        }
    });

    // ===================================================================
    // 3. DATABASE BACKUP & RESTORE
    // ===================================================================
    const backupDbSelect = document.getElementById("backup-db-select");
    const backupNotesInput = document.getElementById("backup-notes-input");
    const btnCreateBackup = document.getElementById("btn-create-backup");
    const btnRefreshBackups = document.getElementById("btn-refresh-backups");
    const tableBackupBody = document.querySelector("#table-backup-history tbody");

    const modalRestore = document.getElementById("modal-confirm-restore");
    const btnCloseRestoreModal = document.getElementById("btn-close-restore-modal");
    const btnCancelRestore = document.getElementById("btn-cancel-restore");
    const restoreConfirmCheckbox = document.getElementById("restore-confirm-checkbox");
    const btnExecuteRestore = document.getElementById("btn-execute-restore");
    let pendingRestoreBackupId = null;

    async function initBackupRestoreView() {
        const conns = await fetchSqliteConnections();
        if (backupDbSelect) {
            const cur = backupDbSelect.value;
            backupDbSelect.innerHTML =
                `<option value="">Select SQLite database...</option>` +
                conns.map((c) => `<option value="${c.id}">${esc(c.name)} (${esc(c.database_name)})</option>`).join("");
            if (cur && [...backupDbSelect.options].some((o) => o.value === cur)) backupDbSelect.value = cur;
            else if (conns.length > 0) backupDbSelect.value = String(conns[0].id);
        }
        await loadBackupHistory();
    }

    async function loadBackupHistory() {
        if (!tableBackupBody) return;
        try {
            const res = await fetch("/api/backups");
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            const backups = data.backups || [];
            if (backups.length === 0) {
                tableBackupBody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-muted">No backups created yet. Select a database above and click Create Backup.</td></tr>`;
                return;
            }
            tableBackupBody.innerHTML = backups
                .map((b) => {
                    const stCls = b.status === "COMPLETED" || b.status === "RESTORED" ? "badge-success" : "badge-danger";
                    const typeCls = b.backup_type === "PRE_RESTORE" ? "badge-warning" : "badge-primary";
                    return `
                        <tr>
                            <td><code>#${b.id}</code></td>
                            <td><strong>${esc(b.database_name)}</strong></td>
                            <td><code>${esc(b.backup_filename)}</code></td>
                            <td><span class="badge-status-pill ${typeCls}">${esc(b.backup_type)}</span></td>
                            <td>${b.file_size_kb} KB</td>
                            <td><span class="badge-status-pill ${stCls}">${esc(b.status)}</span></td>
                            <td><span class="audit-timestamp">${esc(b.created_at)}</span></td>
                            <td>
                                <div class="d-flex gap-1">
                                    ${b.file_exists ? `<a href="/api/backups/${b.id}/download" class="btn btn-xs btn-outline-primary">Download</a>` : ""}
                                    ${b.file_exists ? `<button class="btn btn-xs btn-outline-secondary btn-validate-backup" data-id="${b.id}">Validate</button>` : ""}
                                    ${b.file_exists && b.status !== "FAILED" ? `<button class="btn btn-xs btn-primary btn-restore-backup" data-id="${b.id}" data-file="${esc(b.backup_filename)}" data-db="${esc(b.database_name)}">Restore</button>` : ""}
                                </div>
                            </td>
                        </tr>
                    `;
                })
                .join("");

            tableBackupBody.querySelectorAll(".btn-validate-backup").forEach((btn) => {
                btn.addEventListener("click", () => validateBackupById(btn.dataset.id));
            });
            tableBackupBody.querySelectorAll(".btn-restore-backup").forEach((btn) => {
                btn.addEventListener("click", () => openRestoreConfirmation(btn.dataset.id, btn.dataset.file, btn.dataset.db));
            });
        } catch (err) {
            tableBackupBody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-danger">${esc(err.message)}</td></tr>`;
        }
    }

    async function validateBackupById(backupId) {
        try {
            const res = await fetch(`/api/backups/${backupId}/validate`, { method: "POST" });
            const data = await res.json();
            const v = data.validation || {};
            if (v.valid) {
                toast(`Backup #${backupId} verified! Integrity OK (${v.table_count} tables).`, "success");
            } else {
                toast(`Validation failed: ${v.error || data.message}`, "danger");
            }
        } catch (err) {
            toast(`Validation error: ${err.message}`, "danger");
        }
    }

    async function openRestoreConfirmation(backupId, filename, dbName) {
        pendingRestoreBackupId = backupId;
        document.getElementById("restore-modal-filename").textContent = filename;
        document.getElementById("restore-modal-target").textContent = dbName;
        const valBox = document.getElementById("restore-modal-validation");
        valBox.innerHTML = `<span class="spinner-sm"></span> Running SQLite integrity & checksum validation...`;
        if (restoreConfirmCheckbox) restoreConfirmCheckbox.checked = false;
        if (btnExecuteRestore) btnExecuteRestore.disabled = true;
        modalRestore?.classList.add("active");

        try {
            const res = await fetch(`/api/backups/${backupId}/validate`, { method: "POST" });
            const data = await res.json();
            const v = data.validation || {};
            if (v.valid) {
                valBox.innerHTML = `<span class="text-success font-weight-bold">VALID</span> — Integrity Check: OK (${v.table_count} tables: ${esc((v.tables || []).join(", "))})`;
            } else {
                valBox.innerHTML = `<span class="text-danger font-weight-bold">INVALID</span> — ${esc(v.error || data.message)}`;
            }
        } catch (err) {
            valBox.innerHTML = `<span class="text-danger">Validation error: ${esc(err.message)}</span>`;
        }
    }

    restoreConfirmCheckbox?.addEventListener("change", () => {
        if (btnExecuteRestore) btnExecuteRestore.disabled = !restoreConfirmCheckbox.checked;
    });
    btnCloseRestoreModal?.addEventListener("click", () => modalRestore?.classList.remove("active"));
    btnCancelRestore?.addEventListener("click", () => modalRestore?.classList.remove("active"));

    btnExecuteRestore?.addEventListener("click", async () => {
        if (!pendingRestoreBackupId || !restoreConfirmCheckbox?.checked) return;
        btnExecuteRestore.disabled = true;
        btnExecuteRestore.innerHTML = `<span class="spinner-sm"></span> Restoring...`;
        try {
            const res = await fetch(`/api/backups/${pendingRestoreBackupId}/restore`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ confirm: true }),
            });
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            toast(data.result.message, "success");
            modalRestore?.classList.remove("active");
            await loadBackupHistory();
            loadSmartAlertsBadge();
        } catch (err) {
            toast(`Restore failed: ${err.message}`, "danger");
            loadSmartAlertsBadge();
        } finally {
            btnExecuteRestore.disabled = false;
            btnExecuteRestore.textContent = "Confirm & Restore Database";
        }
    });

    btnCreateBackup?.addEventListener("click", async () => {
        const connId = backupDbSelect?.value;
        if (!connId) return toast("Select a database to back up.", "warning");
        btnCreateBackup.disabled = true;
        try {
            const res = await fetch("/api/backups/create", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ connection_id: Number(connId), notes: backupNotesInput?.value.trim() || "" }),
            });
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            if (backupNotesInput) backupNotesInput.value = "";
            toast(`Backup created: ${data.backup.backup_filename}`, "success");
            await loadBackupHistory();
        } catch (err) {
            toast(`Backup failed: ${err.message}`, "danger");
            loadSmartAlertsBadge();
            await loadBackupHistory();
        } finally {
            btnCreateBackup.disabled = false;
        }
    });
    btnRefreshBackups?.addEventListener("click", loadBackupHistory);

    // ===================================================================
    // 4. SMART ALERT CENTER
    // ===================================================================
    const alertFilterSev = document.getElementById("alert-filter-severity");
    const alertFilterType = document.getElementById("alert-filter-type");
    const alertFilterStatus = document.getElementById("alert-filter-status");
    const alertFilterRead = document.getElementById("alert-filter-read");
    const btnApplyAlertFilters = document.getElementById("btn-apply-alert-filters");
    const btnRefreshAlerts = document.getElementById("btn-refresh-alerts");
    const btnMarkAllAlertsRead = document.getElementById("btn-mark-all-alerts-read");
    const tableSmartAlertsBody = document.querySelector("#table-smart-alerts tbody");
    const sidebarAlertCount = document.getElementById("sidebar-alert-count");

    function updateAlertSidebarBadge(summary) {
        if (!sidebarAlertCount || !summary) return;
        const cnt = summary.unread ?? summary.unresolved ?? 0;
        sidebarAlertCount.textContent = cnt;
        sidebarAlertCount.classList.toggle("has-unread", cnt > 0);
    }

    async function loadSmartAlertsBadge() {
        try {
            const res = await fetch("/api/alerts");
            const data = await res.json();
            if (data.status === "success" && data.summary) {
                updateAlertSidebarBadge(data.summary);
            }
        } catch {
            // Silent badge update failure
        }
    }

    async function loadSmartAlerts() {
        if (!tableSmartAlertsBody) return;
        const params = new URLSearchParams();
        if (alertFilterSev?.value && alertFilterSev.value !== "ALL") params.set("severity", alertFilterSev.value);
        if (alertFilterType?.value && alertFilterType.value !== "ALL") params.set("alert_type", alertFilterType.value);
        if (alertFilterStatus?.value && alertFilterStatus.value !== "ALL") params.set("status", alertFilterStatus.value);
        if (alertFilterRead?.value && alertFilterRead.value !== "ALL") params.set("read_state", alertFilterRead.value);

        try {
            const res = await fetch(`/api/alerts${params.toString() ? "?" + params.toString() : ""}`);
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);

            const summary = data.summary || {};
            updateAlertSidebarBadge(summary);
            document.getElementById("al-kpi-unread").textContent = summary.unread ?? 0;
            document.getElementById("al-kpi-critical").textContent = summary.critical ?? 0;
            document.getElementById("al-kpi-warning").textContent = summary.warning ?? 0;
            document.getElementById("al-kpi-info").textContent = summary.info ?? 0;
            document.getElementById("al-kpi-resolved").textContent = summary.resolved ?? 0;

            if (alertFilterType && summary.alert_types) {
                const prev = alertFilterType.value || "ALL";
                alertFilterType.innerHTML =
                    `<option value="ALL">All Alert Types</option>` +
                    summary.alert_types.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
                if ([...alertFilterType.options].some((o) => o.value === prev)) alertFilterType.value = prev;
            }

            const alerts = data.alerts || [];
            if (alerts.length === 0) {
                tableSmartAlertsBody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-muted">No alerts match the selected filters.</td></tr>`;
                return;
            }

            tableSmartAlertsBody.innerHTML = alerts
                .map((a) => {
                    const sev = (a.severity || "INFO").toUpperCase();
                    const sevBadge = sev === "CRITICAL" ? "badge-danger" : sev === "WARNING" ? "badge-warning" : "badge-info-pill";
                    const sevLabel = sev === "INFO" ? "Information" : sev;
                    const stBadge = a.status === "RESOLVED" ? "badge-success" : a.status === "UNRESOLVED" ? "badge-danger" : "badge-neutral";
                    const unread = !a.is_read && a.status !== "RESOLVED";

                    return `
                        <tr class="${unread ? "alert-row-unread" : ""}">
                            <td><code>#${a.id}</code></td>
                            <td><span class="badge-status-pill ${sevBadge}">${esc(sevLabel)}</span></td>
                            <td><code class="text-xs">${esc(a.alert_type)}</code></td>
                            <td>
                                <div>${unread ? `<span class="unread-dot" title="Unread"></span>` : ""}<strong>${esc(a.title)}</strong></div>
                                <div class="text-xs text-muted">${esc(a.message)}</div>
                            </td>
                            <td><code>${esc(a.source_entity || "System")}</code></td>
                            <td><span class="badge-status-pill ${stBadge}">${esc(a.status)}</span></td>
                            <td><span class="audit-timestamp">${esc(a.created_at)}</span></td>
                            <td>
                                <div class="d-flex gap-1">
                                    ${unread ? `<button class="btn btn-xs btn-outline-primary btn-alert-read" data-id="${a.id}">Mark Read</button>` : ""}
                                    ${a.status !== "RESOLVED" ? `<button class="btn btn-xs btn-success btn-alert-resolve" data-id="${a.id}">Resolve</button>` : `<span class="text-xs text-success font-weight-bold">Done</span>`}
                                </div>
                            </td>
                        </tr>
                    `;
                })
                .join("");

            tableSmartAlertsBody.querySelectorAll(".btn-alert-read").forEach((b) => {
                b.addEventListener("click", () => updateAlert(b.dataset.id, "READ"));
            });
            tableSmartAlertsBody.querySelectorAll(".btn-alert-resolve").forEach((b) => {
                b.addEventListener("click", () => updateAlert(b.dataset.id, "RESOLVED"));
            });
        } catch (err) {
            tableSmartAlertsBody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-danger">${esc(err.message)}</td></tr>`;
        }
    }

    async function updateAlert(alertId, status) {
        try {
            const res = await fetch(`/api/alerts/${alertId}/status`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ status }),
            });
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            toast(`Alert #${alertId} marked as ${status}.`, "success");
            await loadSmartAlerts();
        } catch (err) {
            toast(`Alert update failed: ${err.message}`, "danger");
        }
    }

    btnApplyAlertFilters?.addEventListener("click", loadSmartAlerts);
    btnRefreshAlerts?.addEventListener("click", loadSmartAlerts);
    btnMarkAllAlertsRead?.addEventListener("click", async () => {
        try {
            const res = await fetch("/api/alerts/mark-all-read", { method: "POST" });
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            toast("All unread alerts marked as read.", "success");
            await loadSmartAlerts();
        } catch (err) {
            toast(`Error: ${err.message}`, "danger");
        }
    });

    // ===================================================================
    // 5. QUERY PERFORMANCE MONITOR
    // ===================================================================
    const perfThresholdInput = document.getElementById("perf-threshold-input");
    const btnSaveThreshold = document.getElementById("btn-save-perf-threshold");
    const perfFilterDb = document.getElementById("perf-filter-db");
    const perfFilterSlow = document.getElementById("perf-filter-slow");
    const btnApplyPerfFilters = document.getElementById("btn-apply-perf-filters");
    const btnRefreshPerf = document.getElementById("btn-refresh-perf");
    const perfRunnerDb = document.getElementById("perf-runner-db");
    const perfRunnerSql = document.getElementById("perf-runner-sql");
    const btnRunSafeQuery = document.getElementById("btn-run-safe-query");

    async function initPerformanceView() {
        const conns = await fetchSqliteConnections();
        if (perfRunnerDb) {
            const cur = perfRunnerDb.value;
            perfRunnerDb.innerHTML = conns.map((c) => `<option value="${c.id}">${esc(c.name)} (${esc(c.database_name)})</option>`).join("");
            if (cur && [...perfRunnerDb.options].some((o) => o.value === cur)) perfRunnerDb.value = cur;
        }
        await loadPerformanceMetrics();
    }

    async function loadPerformanceMetrics() {
        const params = new URLSearchParams();
        if (perfFilterDb?.value && perfFilterDb.value !== "all") params.set("database", perfFilterDb.value);
        if (perfFilterSlow?.value === "true") params.set("slow_only", "true");

        try {
            const res = await fetch(`/api/performance/metrics${params.toString() ? "?" + params.toString() : ""}`);
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);

            const st = data.stats || {};
            if (perfThresholdInput && document.activeElement !== perfThresholdInput) {
                perfThresholdInput.value = data.threshold_ms;
            }
            document.getElementById("perf-kpi-total").textContent = st.total_queries ?? 0;
            document.getElementById("perf-kpi-avg").textContent = `${st.avg_execution_ms ?? 0} ms`;
            document.getElementById("perf-kpi-slow").textContent = st.slow_queries ?? 0;
            document.getElementById("perf-kpi-max").textContent = `${st.max_execution_ms ?? 0} ms`;
            document.getElementById("perf-kpi-storage").textContent = `${st.total_storage_kb ?? 0} KB`;

            if (perfFilterDb && data.database_options) {
                const prev = perfFilterDb.value || "all";
                perfFilterDb.innerHTML =
                    `<option value="all">All Databases</option>` +
                    data.database_options.map((d) => `<option value="${esc(d)}">${esc(d)}</option>`).join("");
                if ([...perfFilterDb.options].some((o) => o.value === prev)) perfFilterDb.value = prev;
            }

            renderTimelineSvgChart(data.timeline || [], data.threshold_ms || 50);
            renderDbLatencySvgChart(data.db_chart || []);
            renderDbSizesTable(data.database_sizes || []);
            renderPerfLogsTable(data.logs || []);
        } catch (err) {
            toast(`Performance telemetry error: ${err.message}`, "danger");
        }
    }

    function renderTimelineSvgChart(points, thresholdMs) {
        const el = document.getElementById("perf-timeline-chart");
        if (!el) return;
        if (!points.length) {
            el.innerHTML = `<span class="text-muted">No query timing samples yet. Run an audit or safe query.</span>`;
            return;
        }
        const w = 480;
        const h = 195;
        const pad = 28;
        const maxVal = Math.max(thresholdMs * 1.15, ...points.map((p) => p.ms), 1);
        const barW = Math.max(10, Math.floor((w - pad * 2) / points.length) - 4);

        const threshY = h - pad - (thresholdMs / maxVal) * (h - pad * 2);
        const bars = points
            .map((p, idx) => {
                const barH = Math.max(3, (p.ms / maxVal) * (h - pad * 2));
                const x = pad + idx * ((w - pad * 2) / points.length);
                const y = h - pad - barH;
                const fill = p.is_slow ? "#E11D48" : "#4F46E5";
                return `
                    <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW}" height="${barH.toFixed(1)}" rx="3" fill="${fill}">
                        <title>${esc(p.database)} (${esc(p.label)}): ${p.ms} ms</title>
                    </rect>
                `;
            })
            .join("");

        el.innerHTML = `
            <svg viewBox="0 0 ${w} ${h}" style="width:100%; height:195px;">
                <line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="#CBD5E1" stroke-width="1"/>
                <line x1="${pad}" y1="${threshY.toFixed(1)}" x2="${w - pad}" y2="${threshY.toFixed(1)}" stroke="#F59E0B" stroke-width="1.5" stroke-dasharray="4 3"/>
                <text x="${w - pad}" y="${Math.max(12, threshY - 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#B45309" font-weight="700">Threshold ${thresholdMs} ms</text>
                ${bars}
                <text x="${pad}" y="14" font-size="10" fill="#64748B">Peak: ${maxVal.toFixed(1)} ms</text>
            </svg>
        `;
    }

    function renderDbLatencySvgChart(dbItems) {
        const el = document.getElementById("perf-db-chart");
        if (!el) return;
        if (!dbItems.length) {
            el.innerHTML = `<span class="text-muted">No per-database latency statistics recorded yet.</span>`;
            return;
        }
        const maxMs = Math.max(...dbItems.map((d) => d.max_ms), 1);
        const rowH = 38;
        const h = Math.max(150, dbItems.length * rowH + 24);
        const w = 480;

        const rowsSvg = dbItems
            .map((d, i) => {
                const y = 16 + i * rowH;
                const avgW = Math.max(4, (d.avg_ms / maxMs) * 230);
                const maxW = Math.max(4, (d.max_ms / maxMs) * 230);
                return `
                    <text x="8" y="${y + 12}" font-size="11" font-weight="700" fill="#0F172A">${esc(d.database.slice(0, 20))}</text>
                    <rect x="165" y="${y}" width="${maxW.toFixed(1)}" height="8" rx="3" fill="#CBD5E1"/>
                    <rect x="165" y="${y + 10}" width="${avgW.toFixed(1)}" height="9" rx="3" fill="#4F46E5"/>
                    <text x="405" y="${y + 14}" font-size="10.5" fill="#334155" font-weight="600">${d.avg_ms} / ${d.max_ms} ms</text>
                `;
            })
            .join("");

        el.innerHTML = `
            <svg viewBox="0 0 ${w} ${h}" style="width:100%; height:${Math.min(h, 220)}px;">
                ${rowsSvg}
            </svg>
        `;
    }

    function renderDbSizesTable(sizes) {
        const tbody = document.querySelector("#table-perf-db-sizes tbody");
        if (!tbody) return;
        tbody.innerHTML = sizes
            .map(
                (d) => `
                <tr>
                    <td><strong>${esc(d.database_name)}</strong><div class="text-xs text-muted">${esc(d.name)}</div></td>
                    <td><span class="badge-status-pill badge-neutral">${esc(d.role)}</span></td>
                    <td>${d.table_count}</td>
                    <td class="font-monospace text-xs">${d.page_count} (${d.page_size} B)</td>
                    <td><strong>${d.size_kb} KB</strong> <span class="text-xs text-muted">(${d.size_mb} MB)</span></td>
                    <td><span class="badge-status-pill ${d.status === "connected" ? "badge-success" : "badge-danger"}">${esc(d.status)}</span></td>
                </tr>
            `
            )
            .join("");
    }

    function renderPerfLogsTable(logs) {
        const tbody = document.querySelector("#table-perf-logs tbody");
        if (!tbody) return;
        if (logs.length === 0) {
            tbody.innerHTML = `<tr><td colspan="9" class="text-center py-4 text-muted">No query execution logs match this filter.</td></tr>`;
            return;
        }
        tbody.innerHTML = logs
            .map(
                (l) => `
                <tr>
                    <td><code>#${l.id}</code></td>
                    <td><strong>${esc(l.database_name)}</strong></td>
                    <td>${esc(l.operation_name)}</td>
                    <td><span class="badge-status-pill badge-neutral">${esc(l.query_type)}</span></td>
                    <td><code class="text-xs">${esc(l.query_preview)}</code></td>
                    <td><strong>${Number(l.execution_time_ms).toFixed(2)} ms</strong></td>
                    <td>${l.rows_returned}</td>
                    <td>${l.is_slow ? `<span class="badge-status-pill badge-danger">SLOW</span>` : `<span class="badge-status-pill badge-success">FAST</span>`}</td>
                    <td><span class="audit-timestamp">${esc(l.executed_at)}</span></td>
                </tr>
            `
            )
            .join("");
    }

    btnSaveThreshold?.addEventListener("click", async () => {
        const val = parseFloat(perfThresholdInput?.value);
        if (!val || val <= 0) return toast("Enter a valid positive millisecond threshold.", "warning");
        try {
            const res = await fetch("/api/performance/threshold", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ threshold_ms: val }),
            });
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            toast(`Slow-query threshold updated to ${data.threshold_ms} ms.`, "success");
            await loadPerformanceMetrics();
        } catch (err) {
            toast(`Threshold update failed: ${err.message}`, "danger");
        }
    });

    btnApplyPerfFilters?.addEventListener("click", loadPerformanceMetrics);
    btnRefreshPerf?.addEventListener("click", loadPerformanceMetrics);

    document.querySelectorAll(".perf-preset-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            if (perfRunnerSql) perfRunnerSql.value = btn.dataset.sql || "";
        });
    });

    btnRunSafeQuery?.addEventListener("click", async () => {
        const connId = perfRunnerDb?.value;
        const sql = perfRunnerSql?.value.trim();
        if (!connId || !sql) return toast("Select a database and enter a read-only SQL query.", "warning");
        btnRunSafeQuery.disabled = true;
        try {
            const res = await fetch("/api/performance/run-query", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ connection_id: Number(connId), sql }),
            });
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            const r = data.result;
            document.getElementById("perf-runner-meta").innerHTML =
                `Executed in <strong>${r.execution_time_ms} ms</strong> | Rows: <strong>${r.row_count}</strong>${r.truncated ? " (capped at 200)" : ""} | ` +
                (r.is_slow ? `<span class="text-danger font-weight-bold">SLOW (&ge; ${r.threshold_ms} ms)</span>` : `<span class="text-success font-weight-bold">FAST</span>`);

            const resBox = document.getElementById("perf-runner-result-box");
            const thead = document.querySelector("#table-perf-runner-results thead");
            const tbody = document.querySelector("#table-perf-runner-results tbody");
            resBox?.classList.remove("d-none");

            if (!r.columns || r.columns.length === 0) {
                thead.innerHTML = "";
                tbody.innerHTML = `<tr><td class="text-muted text-center py-3">Query completed with 0 columns returned.</td></tr>`;
            } else {
                thead.innerHTML = `<tr>${r.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>`;
                tbody.innerHTML =
                    r.rows.length === 0
                        ? `<tr><td colspan="${r.columns.length}" class="text-muted text-center py-3">Query returned 0 rows.</td></tr>`
                        : r.rows
                              .map((row) => `<tr>${r.columns.map((c) => `<td><code>${esc(row[c])}</code></td>`).join("")}</tr>`)
                              .join("");
            }
            await loadPerformanceMetrics();
        } catch (err) {
            document.getElementById("perf-runner-meta").innerHTML = `<span class="text-danger font-weight-bold">Blocked / Error: ${esc(err.message)}</span>`;
            toast(`Query rejected: ${err.message}`, "danger");
        } finally {
            btnRunSafeQuery.disabled = false;
        }
    });

    // ===================================================================
    // 6. DATABASE DEPENDENCY MAPPER
    // ===================================================================
    const depDbSelect = document.getElementById("dep-db-select");
    const btnMapDeps = document.getElementById("btn-map-dependencies");
    const depStage = document.getElementById("dep-diagram-stage");
    const depNodesLayer = document.getElementById("dep-nodes-layer");
    const depSvgEdges = document.getElementById("dep-svg-edges");
    let depZoom = 1.0;

    async function initDependencyMapperView() {
        const conns = await fetchSqliteConnections();
        if (depDbSelect) {
            const cur = depDbSelect.value;
            depDbSelect.innerHTML =
                conns.map((c) => `<option value="${c.id}">${esc(c.name)} (${esc(c.database_name)})</option>`).join("") +
                `<option value="SYSTEM_DB">ChainGuard System Metadata DB (chainguard.db)</option>`;
            if (cur && [...depDbSelect.options].some((o) => o.value === cur)) depDbSelect.value = cur;
            else if (conns.length > 0) depDbSelect.value = String(conns[0].id);
        }
        await loadDependencyGraph();
    }

    async function loadDependencyGraph() {
        const val = depDbSelect?.value;
        if (!val) return;
        const url = val === "SYSTEM_DB" ? `/api/dependencies?system_db=true` : `/api/dependencies?connection_id=${val}`;

        try {
            const res = await fetch(url);
            const data = await res.json();
            if (data.status !== "success") throw new Error(data.message);
            renderDependencyGraph(data.graph);
        } catch (err) {
            toast(`Dependency mapper error: ${err.message}`, "danger");
            if (depNodesLayer) depNodesLayer.innerHTML = `<div class="text-danger text-center py-5">${esc(err.message)}</div>`;
        }
    }

    function renderDependencyGraph(graph) {
        document.getElementById("dep-kpi-tables").textContent = graph.table_count ?? 0;
        document.getElementById("dep-kpi-fks").textContent = graph.relationship_count ?? 0;
        document.getElementById("dep-kpi-m2m").textContent = graph.many_to_many_count ?? 0;
        document.getElementById("dep-kpi-standalone").textContent = graph.standalone_count ?? 0;

        const notice = document.getElementById("dep-no-fk-notice");
        if (!graph.has_foreign_keys) {
            notice.classList.remove("d-none");
            notice.innerHTML = `<strong>No Foreign Keys Defined:</strong> Database <code>${esc(graph.database_name)}</code> has ${graph.table_count} table(s) without explicit <code>FOREIGN KEY</code> constraints. Tables are rendered as standalone entities.`;
        } else {
            notice.classList.add("d-none");
        }

        const nodes = graph.nodes || [];
        const edges = graph.edges || [];

        // Render relationship table
        const edgeTbody = document.querySelector("#table-dep-edges tbody");
        if (edgeTbody) {
            if (edges.length === 0) {
                edgeTbody.innerHTML = `<tr><td colspan="6" class="text-center py-4 text-muted">No foreign-key relationships found in <code>${esc(graph.database_name)}</code>.</td></tr>`;
            } else {
                edgeTbody.innerHTML = edges
                    .map(
                        (e) => `
                        <tr>
                            <td><strong><code>${esc(e.from_table)}</code></strong></td>
                            <td><code>${esc(e.from_column)}</code></td>
                            <td><span class="badge-status-pill badge-primary">${esc(e.cardinality)} (${esc(e.relationship_label)})</span></td>
                            <td><strong><code>${esc(e.to_table)}</code></strong></td>
                            <td><code>${esc(e.to_column)}</code></td>
                            <td class="text-xs text-muted">ON UPDATE ${esc(e.on_update)} / ON DELETE ${esc(e.on_delete)}</td>
                        </tr>
                    `
                    )
                    .join("");
            }
        }

        if (!depNodesLayer || !depSvgEdges || !depStage) return;
        if (nodes.length === 0) {
            depNodesLayer.innerHTML = `<div class="text-muted text-center py-5">This database contains zero tables.</div>`;
            depSvgEdges.innerHTML = "";
            return;
        }

        // Layered topological positioning: parent tables on left/top, children to the right
        const colsPerRow = Math.min(3, Math.max(2, Math.ceil(Math.sqrt(nodes.length))));
        const nodeW = 245;
        const gapX = 95;
        const gapY = 48;
        const startX = 36;
        const startY = 30;

        // Sort so referenced parent tables appear first
        const inDegree = {};
        nodes.forEach((n) => (inDegree[n.table_name] = 0));
        edges.forEach((e) => {
            if (e.from_table !== e.to_table) inDegree[e.from_table] = (inDegree[e.from_table] || 0) + 1;
        });
        const ordered = [...nodes].sort((a, b) => (inDegree[a.table_name] || 0) - (inDegree[b.table_name] || 0));

        const positions = {};
        let rowY = startY;
        let maxRowH = 0;
        let maxX = 960;

        ordered.forEach((n, idx) => {
            const colIdx = idx % colsPerRow;
            if (idx > 0 && colIdx === 0) {
                rowY += maxRowH + gapY;
                maxRowH = 0;
            }
            const estH = 44 + Math.max(1, n.columns.length) * 26;
            maxRowH = Math.max(maxRowH, estH);
            const x = startX + colIdx * (nodeW + gapX);
            positions[n.table_name] = { x, y: rowY, w: nodeW, h: estH };
            maxX = Math.max(maxX, x + nodeW + 60);
        });

        const totalH = Math.max(440, rowY + maxRowH + 60);
        depStage.style.width = `${maxX}px`;
        depStage.style.height = `${totalH}px`;
        depSvgEdges.setAttribute("viewBox", `0 0 ${maxX} ${totalH}`);
        depSvgEdges.setAttribute("width", maxX);
        depSvgEdges.setAttribute("height", totalH);

        depNodesLayer.innerHTML = ordered
            .map((n) => {
                const pos = positions[n.table_name];
                const colsHtml = n.columns
                    .map(
                        (c) => `
                        <div class="erd-col-row">
                            <span class="erd-col-name">
                                ${c.is_pk ? `<span class="erd-key-tag erd-pk">PK</span>` : ""}
                                ${c.is_fk ? `<span class="erd-key-tag erd-fk">FK</span>` : ""}
                                ${esc(c.name)}
                            </span>
                            <span class="erd-col-type">${esc(c.type)}</span>
                        </div>
                    `
                    )
                    .join("");
                return `
                    <div class="erd-table-node" data-table="${esc(n.table_name)}" style="left:${pos.x}px; top:${pos.y}px;">
                        <div class="erd-node-header">
                            <span>${esc(n.table_name)}</span>
                            <span class="erd-node-rows">${n.row_count} rows</span>
                        </div>
                        <div class="erd-node-cols">${colsHtml}</div>
                    </div>
                `;
            })
            .join("");

        // Measure actual rendered heights and draw crisp SVG orthogonal/bezier edges
        requestAnimationFrame(() => {
            depNodesLayer.querySelectorAll(".erd-table-node").forEach((el) => {
                const t = el.dataset.table;
                if (positions[t]) positions[t].h = el.offsetHeight;
            });

            const markerDef = `
                <defs>
                    <marker id="erd-arrow" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
                        <polygon points="0 0, 10 3.5, 0 7" fill="#4F46E5" />
                    </marker>
                </defs>
            `;
            const paths = edges
                .map((e, idx) => {
                    const src = positions[e.from_table];
                    const tgt = positions[e.to_table];
                    if (!src || !tgt) return "";

                    const srcCenterX = src.x + src.w / 2;
                    const tgtCenterX = tgt.x + tgt.w / 2;
                    const startPtX = srcCenterX >= tgtCenterX ? src.x : src.x + src.w;
                    const endPtX = srcCenterX >= tgtCenterX ? tgt.x + tgt.w : tgt.x;
                    const startPtY = src.y + Math.min(src.h - 14, 46 + (idx % 3) * 12);
                    const endPtY = tgt.y + 24;
                    const ctrlOffset = Math.max(45, Math.abs(endPtX - startPtX) * 0.45);
                    const c1x = srcCenterX >= tgtCenterX ? startPtX - ctrlOffset : startPtX + ctrlOffset;
                    const c2x = srcCenterX >= tgtCenterX ? endPtX + ctrlOffset : endPtX - ctrlOffset;

                    const labelX = (startPtX + endPtX) / 2;
                    const labelY = (startPtY + endPtY) / 2 - 6;

                    return `
                        <g class="erd-edge-group" data-from="${esc(e.from_table)}" data-to="${esc(e.to_table)}">
                            <path d="M ${startPtX} ${startPtY} C ${c1x} ${startPtY}, ${c2x} ${endPtY}, ${endPtX} ${endPtY}"
                                  fill="none" stroke="#4F46E5" stroke-width="2" marker-end="url(#erd-arrow)" opacity="0.82"/>
                            <rect x="${labelX - 18}" y="${labelY - 10}" width="36" height="16" rx="4" fill="#EEF2FF" stroke="#C7D2FE"/>
                            <text x="${labelX}" y="${labelY + 1}" text-anchor="middle" font-size="10" font-weight="800" fill="#4338CA">${esc(e.cardinality)}</text>
                        </g>
                    `;
                })
                .join("");

            depSvgEdges.innerHTML = markerDef + paths;
        });

        // Interactive node focus highlight
        depNodesLayer.querySelectorAll(".erd-table-node").forEach((nodeEl) => {
            nodeEl.addEventListener("click", (ev) => {
                ev.stopPropagation();
                const selected = nodeEl.dataset.table;
                const related = new Set([selected]);
                edges.forEach((e) => {
                    if (e.from_table === selected) related.add(e.to_table);
                    if (e.to_table === selected) related.add(e.from_table);
                });
                depNodesLayer.querySelectorAll(".erd-table-node").forEach((el) => {
                    el.classList.toggle("active-node", el.dataset.table === selected);
                    el.classList.toggle("dimmed-node", !related.has(el.dataset.table));
                });
                depSvgEdges.querySelectorAll(".erd-edge-group").forEach((g) => {
                    const isRel = g.dataset.from === selected || g.dataset.to === selected;
                    g.style.opacity = isRel ? "1" : "0.18";
                });
            });
        });

        depStage.addEventListener("click", () => {
            depNodesLayer.querySelectorAll(".erd-table-node").forEach((el) => {
                el.classList.remove("active-node", "dimmed-node");
            });
            depSvgEdges.querySelectorAll(".erd-edge-group").forEach((g) => {
                g.style.opacity = "1";
            });
        });
    }

    depDbSelect?.addEventListener("change", loadDependencyGraph);
    btnMapDeps?.addEventListener("click", loadDependencyGraph);
    document.getElementById("btn-dep-zoom-in")?.addEventListener("click", () => {
        depZoom = Math.min(1.6, +(depZoom + 0.15).toFixed(2));
        if (depStage) depStage.style.transform = `scale(${depZoom})`;
    });
    document.getElementById("btn-dep-zoom-out")?.addEventListener("click", () => {
        depZoom = Math.max(0.6, +(depZoom - 0.15).toFixed(2));
        if (depStage) depStage.style.transform = `scale(${depZoom})`;
    });
    document.getElementById("btn-dep-zoom-reset")?.addEventListener("click", () => {
        depZoom = 1.0;
        if (depStage) depStage.style.transform = "scale(1)";
    });

    // ===================================================================
    // VIEW ACTIVATION HOOK
    // ===================================================================
    window.addEventListener("chainguard:viewchange", (e) => {
        const viewId = e.detail?.viewId;
        if (viewId === "view-advanced-reports") loadAdvancedReports();
        else if (viewId === "view-schema-tracker") initSchemaTrackerView();
        else if (viewId === "view-backup-restore") initBackupRestoreView();
        else if (viewId === "view-alerts") loadSmartAlerts();
        else if (viewId === "view-performance") initPerformanceView();
        else if (viewId === "view-dependencies") initDependencyMapperView();
    });

    // Load initial unread alert badge on startup
    loadSmartAlertsBadge();
});
