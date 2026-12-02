/**
 * ChainGuard - Database Consistency & Integrity Monitoring System
 * Enterprise SaaS Client Controller (Single Page Application)
 * Inspired by Stripe, Linear, Datadog & Modern Cloud Platforms
 */

document.addEventListener("DOMContentLoaded", () => {
    // Application State Cache
    let cachedConnections = [];
    let currentConsistencyReport = null;
    let currentQualityReport = null;
    let currentResolvingFinding = null;
    let cachedAuditHistory = [];

    // ===================================================================
    // DOM CACHE
    // ===================================================================
    // Navigation & Layout
    const navItems = document.querySelectorAll(".nav-item");
    const pageViews = document.querySelectorAll(".page-view");
    const topbarCurrentPage = document.getElementById("topbar-current-page");
    const sidebar = document.getElementById("app-sidebar");
    const sidebarBackdrop = document.getElementById("sidebar-backdrop");
    const mobileSidebarToggle = document.getElementById("mobile-sidebar-toggle");
    const mobileSidebarClose = document.getElementById("mobile-sidebar-close");

    // Header Badges
    const topbarDbLabel = document.getElementById("topbar-db-label");
    const sidebarDbCount = document.getElementById("sidebar-db-count");

    // Dashboard View Elements
    const dashScoreValue = document.getElementById("dash-score-value");
    const dashScoreBadge = document.getElementById("dash-score-badge");
    const dashDonutProgress = document.getElementById("dash-donut-progress");
    const dashKpiConnCount = document.getElementById("dash-kpi-conn-count");
    const dashKpiTotalAudits = document.getElementById("dash-kpi-total-audits");
    const dashKpiDiscrepancies = document.getElementById("dash-kpi-discrepancies");
    const dashKpiQualityIssues = document.getElementById("dash-kpi-quality-issues");
    const tableDashRecentBody = document.querySelector("#table-dash-recent tbody");
    const dashBtnRunConsistency = document.getElementById("dash-btn-run-consistency");
    const dashBtnRunQuality = document.getElementById("dash-btn-run-quality");
    const dashBtnViewAllHistory = document.getElementById("dash-btn-view-all-history");

    // Connections View Elements
    const connectionsGrid = document.getElementById("connections-cards-grid");
    const btnRefreshConnections = document.getElementById("btn-refresh-connections");
    const btnOpenAddConnModal = document.getElementById("btn-open-add-conn-modal");
    const schemaInspectorTitle = document.getElementById("schema-inspector-title");
    const tableConnectionCatalogBody = document.querySelector("#table-connection-catalog tbody");

    // Consistency View Elements
    const selectSourceDb = document.getElementById("consistency-source-db");
    const selectTargetDb = document.getElementById("consistency-target-db");
    const selectConsistencyTable = document.getElementById("consistency-table");
    const selectConsistencyPk = document.getElementById("consistency-pk");
    const btnRunConsistencyCheck = document.getElementById("btn-run-consistency-check");
    const consistencyMetricsBar = document.getElementById("consistency-metrics-bar");
    const cmScore = document.getElementById("cm-score");
    const cmTotal = document.getElementById("cm-total");
    const cmMatching = document.getElementById("cm-matching");
    const cmMissing = document.getElementById("cm-missing");
    const cmExtra = document.getElementById("cm-extra");
    const cmMismatches = document.getElementById("cm-mismatches");
    const cmDuplicates = document.getElementById("cm-duplicates");
    const tableConsistencyFindingsBody = document.querySelector("#table-consistency-findings tbody");
    const btnExportConsistencyCsv = document.getElementById("btn-export-consistency-csv");

    // Quality View Elements
    const selectQualityDb = document.getElementById("quality-target-db");
    const selectQualityTable = document.getElementById("quality-table");
    const selectQualityPk = document.getElementById("quality-pk");
    const btnRunQualityCheck = document.getElementById("btn-run-quality-check");
    const qualityMetricsBar = document.getElementById("quality-metrics-bar");
    const qmScore = document.getElementById("qm-score");
    const qmTotal = document.getElementById("qm-total");
    const qmIssues = document.getElementById("qm-issues");
    const qmNulls = document.getElementById("qm-nulls");
    const qmDups = document.getElementById("qm-dups");
    const qmEmails = document.getElementById("qm-emails");
    const qmRanges = document.getElementById("qm-ranges");
    const tableQualityFindingsBody = document.querySelector("#table-quality-findings tbody");

    // Reports View Elements
    const tableAuditHistoryBody = document.querySelector("#table-audit-history tbody");
    const inputAuditSearch = document.getElementById("input-audit-search");
    const btnExportLatestCsv = document.getElementById("btn-export-latest-csv");
    const btnPrintLatestPdf = document.getElementById("btn-print-latest-pdf");

    // Demonstration & Simulation Utilities
    const sidebarBtnSimulateDrift = document.getElementById("sidebar-btn-simulate-drift");
    const sidebarBtnResetDemo = document.getElementById("sidebar-btn-reset-demo");

    // Smart Resolver Modal Elements
    const modalSmartResolver = document.getElementById("modal-smart-resolver");
    const btnCloseResolverModal = document.getElementById("btn-close-resolver-modal");
    const btnCancelResolver = document.getElementById("btn-cancel-resolver");
    const btnApplyResolution = document.getElementById("btn-apply-resolution");
    const resolverModalTitle = document.getElementById("resolver-modal-title");
    const resolverSeverityBadge = document.getElementById("resolver-severity-badge");
    const resolverWhatHappened = document.getElementById("resolver-what-happened");
    const resolverWhyHappened = document.getElementById("resolver-why-happened");
    const resolverImpact = document.getElementById("resolver-impact");
    const resolverCorrection = document.getElementById("resolver-correction");
    const resolverTargetDbName = document.getElementById("resolver-target-db-name");
    const resolverSqlCode = document.getElementById("resolver-sql-code");

    // Add Connection Modal Elements
    const modalAddConnection = document.getElementById("modal-add-connection");
    const btnCloseAddConnModal = document.getElementById("btn-close-add-conn-modal");
    const addConnType = document.getElementById("add-conn-type");
    const addConnName = document.getElementById("add-conn-name");
    const fieldsSqlite = document.getElementById("fields-sqlite");
    const fieldsMysql = document.getElementById("fields-mysql");
    const addConnFilepath = document.getElementById("add-conn-filepath");
    const addConnHost = document.getElementById("add-conn-host");
    const addConnPort = document.getElementById("add-conn-port");
    const addConnDbname = document.getElementById("add-conn-dbname");
    const addConnUser = document.getElementById("add-conn-user");
    const addConnPass = document.getElementById("add-conn-pass");
    const addConnTestFeedback = document.getElementById("add-conn-test-feedback");
    const btnTestNewConn = document.getElementById("btn-test-new-conn");
    const btnSaveNewConn = document.getElementById("btn-save-new-conn");

    // ===================================================================
    // 1. ROUTING & NAVIGATION
    // ===================================================================
    function switchView(targetViewId) {
        navItems.forEach(item => {
            if (item.getAttribute("data-view") === targetViewId) {
                item.classList.add("active");
                const label = item.querySelector(".nav-label");
                if (label && topbarCurrentPage) {
                    topbarCurrentPage.textContent = label.textContent;
                }
            } else {
                item.classList.remove("active");
            }
        });

        pageViews.forEach(view => {
            if (view.id === targetViewId) {
                view.classList.add("active");
            } else {
                view.classList.remove("active");
            }
        });

        // Close mobile sidebar if open
        if (sidebar) sidebar.classList.remove("mobile-open");
        if (sidebarBackdrop) sidebarBackdrop.classList.remove("active");

        // View-specific data refreshing
        if (targetViewId === "view-dashboard") {
            loadDashboardStats();
            loadRecentAudits();
        } else if (targetViewId === "view-connections") {
            loadConnections();
        } else if (targetViewId === "view-consistency") {
            populateConsistencyDropdowns();
        } else if (targetViewId === "view-quality") {
            populateQualityDropdowns();
        } else if (targetViewId === "view-reports") {
            loadFullAuditHistory();
        }

        window.dispatchEvent(new CustomEvent("chainguard:viewchange", { detail: { viewId: targetViewId } }));
    }

    navItems.forEach(btn => {
        btn.addEventListener("click", () => {
            const viewId = btn.getAttribute("data-view");
            if (viewId) switchView(viewId);
        });
    });

    if (dashBtnRunConsistency) dashBtnRunConsistency.addEventListener("click", () => switchView("view-consistency"));
    if (dashBtnRunQuality) dashBtnRunQuality.addEventListener("click", () => switchView("view-quality"));
    if (dashBtnViewAllHistory) dashBtnViewAllHistory.addEventListener("click", () => switchView("view-reports"));

    // Mobile Sidebar Toggles
    if (mobileSidebarToggle) {
        mobileSidebarToggle.addEventListener("click", () => {
            if (sidebar) sidebar.classList.add("mobile-open");
            if (sidebarBackdrop) sidebarBackdrop.classList.add("active");
        });
    }
    if (mobileSidebarClose) {
        mobileSidebarClose.addEventListener("click", () => {
            if (sidebar) sidebar.classList.remove("mobile-open");
            if (sidebarBackdrop) sidebarBackdrop.classList.remove("active");
        });
    }
    if (sidebarBackdrop) {
        sidebarBackdrop.addEventListener("click", () => {
            if (sidebar) sidebar.classList.remove("mobile-open");
            if (sidebarBackdrop) sidebarBackdrop.classList.remove("active");
        });
    }

    // ===================================================================
    // 2. TOAST NOTIFICATIONS
    // ===================================================================
    function showToast(message, type = "info") {
        const container = document.getElementById("toast-container");
        if (!container) return;
        const toast = document.createElement("div");
        toast.className = `toast-msg toast-${type}`;
        toast.innerHTML = `
            <div class="toast-content">
                <span>${escapeHtml(message)}</span>
            </div>
            <button class="toast-close" onclick="this.parentElement.remove()">&times;</button>
        `;
        container.appendChild(toast);
        setTimeout(() => {
            if (toast.parentElement) toast.remove();
        }, 5000);
    }

    // ===================================================================
    // 3. DASHBOARD METRICS & RECENT AUDITS
    // ===================================================================
    async function loadDashboardStats() {
        try {
            const res = await fetch("/api/dashboard/stats");
            const data = await res.json();
            if (data.status === "success") {
                const s = data.stats;
                const score = parseFloat(s.health_score || 100).toFixed(1);

                if (dashScoreValue) dashScoreValue.textContent = `${score}%`;
                if (dashScoreBadge) {
                    dashScoreBadge.textContent = score >= 90 ? "Optimal" : (score >= 70 ? "Degraded" : "Critical");
                    dashScoreBadge.className = `badge-status-pill ${score >= 90 ? 'badge-success' : (score >= 70 ? 'badge-warning' : 'badge-danger')}`;
                }
                if (dashDonutProgress) {
                    dashDonutProgress.setAttribute("stroke-dasharray", `${score}, 100`);
                    dashDonutProgress.style.stroke = score >= 90 ? "#10B981" : (score >= 70 ? "#F59E0B" : "#EF4444");
                }
                if (dashKpiTotalAudits) dashKpiTotalAudits.textContent = s.recent_audits_count || 0;
                if (dashKpiDiscrepancies) dashKpiDiscrepancies.textContent = s.total_discrepancies || 0;
                if (dashKpiQualityIssues) dashKpiQualityIssues.textContent = s.active_alerts_count || 0;
            }
        } catch (err) {
            console.error("Failed to load dashboard stats:", err);
        }
    }

    async function loadRecentAudits() {
        try {
            const res = await fetch("/api/history");
            const data = await res.json();
            if (data.status === "success" && tableDashRecentBody) {
                const audits = data.history.slice(0, 5);
                if (audits.length === 0) {
                    tableDashRecentBody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No recent audits found. Run a consistency check or data quality audit.</td></tr>`;
                    return;
                }
                tableDashRecentBody.innerHTML = audits.map(a => {
                    const score = parseFloat(a.consistency_score || 0).toFixed(1);
                    const scoreCls = score >= 90 ? 'text-success font-weight-bold' : (score >= 70 ? 'text-warning font-weight-bold' : 'text-danger font-weight-bold');
                    const badgeCls = a.audit_type === 'data_quality' ? 'badge-purple' : (a.audit_type === 'resolution_applied' ? 'badge-success' : 'badge-primary');
                    return `
                        <tr>
                            <td><code>#${a.id}</code></td>
                            <td><span class="audit-timestamp">${a.audit_timestamp || '--'}</span></td>
                            <td><strong>${escapeHtml(a.name || 'Audit')}</strong></td>
                            <td><span class="badge-status-pill ${badgeCls}">${a.audit_type || 'Reconciliation'}</span></td>
                            <td><span class="font-weight-bold">${a.total_source || a.total_records || 0}</span></td>
                            <td class="${scoreCls}">${score}%</td>
                            <td><span class="badge-status-pill badge-success"><span class="status-indicator-dot online" style="width:6px;height:6px;"></span> ${a.status || 'COMPLETED'}</span></td>
                        </tr>
                    `;
                }).join("");
            }
        } catch (err) {
            console.error("Failed to load recent audits:", err);
        }
    }

    // ===================================================================
    // 4. DATABASE CONNECTIONS MANAGEMENT
    // ===================================================================
    async function loadConnections() {
        try {
            const res = await fetch("/api/connections");
            const data = await res.json();
            if (data.status === "success") {
                cachedConnections = data.connections || [];
                if (sidebarDbCount) sidebarDbCount.textContent = cachedConnections.length;
                if (dashKpiConnCount) dashKpiConnCount.textContent = cachedConnections.length;
                if (topbarDbLabel) topbarDbLabel.textContent = `${cachedConnections.length} Databases Connected`;

                renderConnectionsGrid();
                populateConsistencyDropdowns();
                populateQualityDropdowns();
            }
        } catch (err) {
            console.error("Failed to fetch connections:", err);
        }
    }

    function renderConnectionsGrid() {
        if (!connectionsGrid) return;
        if (cachedConnections.length === 0) {
            connectionsGrid.innerHTML = `<div class="p-4 text-center text-muted">No database connections found. Click "+ Add New Connection" to register a database.</div>`;
            return;
        }

        connectionsGrid.innerHTML = cachedConnections.map(c => {
            const isSqlite = c.db_type === "sqlite";
            const engineLabel = isSqlite ? "SQLite 3" : "MySQL 8.x";
            const locationStr = isSqlite ? (c.file_path || "chainguard.db") : `${c.host}:${c.port} / ${c.database_name}`;
            const statusBadge = c.status === "connected"
                ? `<span class="badge-status-pill badge-success"><span class="status-indicator-dot online"></span> Connected</span>`
                : `<span class="badge-status-pill badge-neutral">${c.status || 'Untested'}</span>`;

            return `
                <div class="connection-card">
                    <div class="conn-card-header">
                        <div>
                            <span class="engine-tag ${isSqlite ? 'tag-sqlite' : 'tag-mysql'}">${engineLabel}</span>
                            <h4 class="conn-name mt-1">${escapeHtml(c.name)}</h4>
                        </div>
                        ${statusBadge}
                    </div>
                    <div class="conn-location-text">
                        <code>${escapeHtml(locationStr)}</code>
                    </div>
                    <div class="conn-card-footer">
                        <button class="btn btn-xs btn-outline-primary btn-inspect-conn" data-id="${c.id}" data-name="${escapeHtml(c.name)}">
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
                            Inspect Tables
                        </button>
                        <div class="d-flex gap-1">
                            <button class="btn btn-xs btn-outline-secondary btn-test-conn" data-id="${c.id}" title="Test Ping Latency">
                                Test Ping
                            </button>
                            <button class="btn btn-xs btn-outline-danger btn-delete-conn" data-id="${c.id}" title="Remove Connection">
                                &times;
                            </button>
                        </div>
                    </div>
                </div>
            `;
        }).join("");

        // Attach action listeners
        connectionsGrid.querySelectorAll(".btn-inspect-conn").forEach(b => {
            b.addEventListener("click", () => inspectConnection(b.dataset.id, b.dataset.name));
        });
        connectionsGrid.querySelectorAll(".btn-test-conn").forEach(b => {
            b.addEventListener("click", () => testExistingConnection(b.dataset.id));
        });
        connectionsGrid.querySelectorAll(".btn-delete-conn").forEach(b => {
            b.addEventListener("click", () => deleteConnection(b.dataset.id));
        });
    }

    async function inspectConnection(connId, connName) {
        if (schemaInspectorTitle) schemaInspectorTitle.textContent = `Catalog: ${connName}`;
        if (!tableConnectionCatalogBody) return;
        tableConnectionCatalogBody.innerHTML = `<tr><td colspan="4" class="text-center py-4"><span class="spinner-sm"></span> Introspecting database tables...</td></tr>`;

        try {
            const res = await fetch(`/api/connections/${connId}/tables`);
            const data = await res.json();
            if (data.status === "success") {
                const tables = data.tables || [];
                if (tables.length === 0) {
                    tableConnectionCatalogBody.innerHTML = `<tr><td colspan="4" class="text-center py-4 text-muted">No tables found in this database.</td></tr>`;
                    return;
                }

                tableConnectionCatalogBody.innerHTML = tables.map(t => `
                    <tr>
                        <td><strong><code>${escapeHtml(t.table_name)}</code></strong></td>
                        <td><span class="badge-status-pill badge-neutral font-monospace">${t.row_count} records</span></td>
                        <td><button class="btn btn-xs btn-link p-0 btn-view-schema" data-conn="${connId}" data-table="${escapeHtml(t.table_name)}">View Schema & Keys &rarr;</button></td>
                        <td>
                            <button class="btn btn-xs btn-outline-primary btn-quick-reconcile" data-conn="${connId}" data-table="${escapeHtml(t.table_name)}">
                                Select in Consistency Monitor
                            </button>
                        </td>
                    </tr>
                `).join("");

                tableConnectionCatalogBody.querySelectorAll(".btn-view-schema").forEach(b => {
                    b.addEventListener("click", () => showTableSchemaModal(b.dataset.conn, b.dataset.table));
                });
                tableConnectionCatalogBody.querySelectorAll(".btn-quick-reconcile").forEach(b => {
                    b.addEventListener("click", () => {
                        switchView("view-consistency");
                        if (selectSourceDb) selectSourceDb.value = b.dataset.conn;
                        handleSourceDbChange();
                    });
                });
            } else {
                tableConnectionCatalogBody.innerHTML = `<tr><td colspan="4" class="text-center py-4 text-danger">Failed to introspect: ${data.message}</td></tr>`;
            }
        } catch (err) {
            tableConnectionCatalogBody.innerHTML = `<tr><td colspan="4" class="text-center py-4 text-danger">Connection error: ${err.message}</td></tr>`;
        }
    }

    async function showTableSchemaModal(connId, tableName) {
        try {
            const res = await fetch(`/api/connections/${connId}/schema?table=${encodeURIComponent(tableName)}`);
            const data = await res.json();
            if (data.status === "success") {
                const s = data.schema;
                const cols = s.columns || [];
                const colNames = cols.map(c => `${c.name} (${c.data_type || 'TEXT'}${c.is_primary_key ? ' PK' : ''})`).join(", ");
                showToast(`Table '${tableName}' has ${cols.length} columns: ${colNames}`, "info");
            }
        } catch (e) {
            console.error(e);
        }
    }

    async function testExistingConnection(connId) {
        showToast("Testing database connection latency...", "info");
        try {
            const res = await fetch(`/api/connections/test`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ conn_id: connId })
            });
            const data = await res.json();
            if (data.status === "success") {
                showToast(`Success! Latency: ${data.result.latency_ms || 1.2} ms (${data.result.version || 'Connected'})`, "success");
            } else {
                showToast(`Connection test failed: ${data.result?.error || 'Unknown error'}`, "danger");
            }
        } catch (err) {
            showToast(`Connection error: ${err.message}`, "danger");
        }
    }

    async function deleteConnection(connId) {
        if (!confirm("Are you sure you want to remove this connection profile?")) return;
        try {
            const res = await fetch(`/api/connections/${connId}`, { method: "DELETE" });
            const data = await res.json();
            if (data.status === "success") {
                showToast("Connection deleted successfully", "success");
                loadConnections();
            } else {
                showToast(`Failed to delete: ${data.message}`, "danger");
            }
        } catch (err) {
            showToast(`Error: ${err.message}`, "danger");
        }
    }

    // Add Connection Modal Handlers
    if (btnOpenAddConnModal) {
        btnOpenAddConnModal.addEventListener("click", () => {
            if (modalAddConnection) modalAddConnection.classList.add("active");
            if (addConnTestFeedback) addConnTestFeedback.classList.add("d-none");
        });
    }
    if (btnCloseAddConnModal) {
        btnCloseAddConnModal.addEventListener("click", () => {
            if (modalAddConnection) modalAddConnection.classList.remove("active");
        });
    }
    if (addConnType) {
        addConnType.addEventListener("change", () => {
            const isSqlite = addConnType.value === "sqlite";
            if (fieldsSqlite) fieldsSqlite.classList.toggle("d-none", !isSqlite);
            if (fieldsMysql) fieldsMysql.classList.toggle("d-none", isSqlite);
        });
    }
    if (btnTestNewConn) {
        btnTestNewConn.addEventListener("click", async () => {
            const payload = {
                db_type: addConnType.value,
                name: addConnName.value,
                file_path: addConnFilepath.value,
                host: addConnHost.value,
                port: addConnPort.value,
                database_name: addConnDbname.value,
                username: addConnUser.value,
                password: addConnPass.value
            };
            if (addConnTestFeedback) {
                addConnTestFeedback.className = "connection-test-result p-2 mt-2 rounded bg-light text-muted";
                addConnTestFeedback.textContent = "Testing connection...";
                addConnTestFeedback.classList.remove("d-none");
            }
            try {
                const res = await fetch("/api/connections/test", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });
                const data = await res.json();
                if (data.status === "success") {
                    addConnTestFeedback.className = "connection-test-result p-2 mt-2 rounded alert-success";
                    addConnTestFeedback.textContent = `Connected! ${data.result.version || ''} (${data.result.latency_ms || 0} ms)`;
                } else {
                    addConnTestFeedback.className = "connection-test-result p-2 mt-2 rounded alert-danger";
                    addConnTestFeedback.textContent = `Connection failed: ${data.result.error || data.result.message}`;
                }
            } catch (err) {
                if (addConnTestFeedback) {
                    addConnTestFeedback.className = "connection-test-result p-2 mt-2 rounded alert-danger";
                    addConnTestFeedback.textContent = `Error: ${err.message}`;
                }
            }
        });
    }
    if (btnSaveNewConn) {
        btnSaveNewConn.addEventListener("click", async () => {
            if (!addConnName.value.trim()) {
                alert("Please provide a meaningful name for this connection.");
                return;
            }
            const payload = {
                db_type: addConnType.value,
                name: addConnName.value.trim(),
                file_path: addConnFilepath.value.trim(),
                host: addConnHost.value.trim(),
                port: parseInt(addConnPort.value) || 3306,
                database_name: addConnDbname.value.trim(),
                username: addConnUser.value.trim(),
                password: addConnPass.value
            };
            try {
                const res = await fetch("/api/connections", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });
                const data = await res.json();
                if (data.status === "success") {
                    showToast("Database connection added successfully!", "success");
                    if (modalAddConnection) modalAddConnection.classList.remove("active");
                    addConnName.value = "";
                    loadConnections();
                } else {
                    alert(`Failed to save: ${data.message}`);
                }
            } catch (err) {
                alert(`Error: ${err.message}`);
            }
        });
    }
    if (btnRefreshConnections) {
        btnRefreshConnections.addEventListener("click", () => {
            loadConnections();
            showToast("Database connections refreshed.", "info");
        });
    }

    // ===================================================================
    // 5. CONSISTENCY MONITOR CONTROLLER
    // ===================================================================
    function populateConsistencyDropdowns() {
        if (!selectSourceDb || !selectTargetDb) return;
        const currentSrc = selectSourceDb.value;
        const currentTgt = selectTargetDb.value;

        const optionsHtml = `<option value="">Select database...</option>` +
            cachedConnections.map(c => `<option value="${c.id}">${escapeHtml(c.name)} (${c.database_name || c.file_path || 'SQLite'})</option>`).join("");

        selectSourceDb.innerHTML = optionsHtml;
        selectTargetDb.innerHTML = optionsHtml;

        // Default to Bank Primary as Source, Bank Replica as Target if available
        const primaryConn = cachedConnections.find(c => c.name.toLowerCase().includes("primary"));
        const replicaConn = cachedConnections.find(c => c.name.toLowerCase().includes("replica"));

        if (primaryConn) selectSourceDb.value = primaryConn.id;
        else if (currentSrc) selectSourceDb.value = currentSrc;

        if (replicaConn) selectTargetDb.value = replicaConn.id;
        else if (currentTgt) selectTargetDb.value = currentTgt;

        handleSourceDbChange();
    }

    if (selectSourceDb) {
        selectSourceDb.addEventListener("change", handleSourceDbChange);
    }
    if (selectConsistencyTable) {
        selectConsistencyTable.addEventListener("change", handleConsistencyTableChange);
    }

    async function handleSourceDbChange() {
        const srcId = selectSourceDb ? selectSourceDb.value : null;
        if (!srcId || !selectConsistencyTable) return;

        try {
            const res = await fetch(`/api/connections/${srcId}/tables`);
            const data = await res.json();
            if (data.status === "success") {
                const tables = data.tables || [];
                selectConsistencyTable.innerHTML = `<option value="">Select table...</option>` +
                    tables.map(t => `<option value="${escapeHtml(t.table_name)}">${escapeHtml(t.table_name)} (${t.row_count} rows)</option>`).join("");

                // Default to accounts or customers if available
                const defaultTable = tables.find(t => t.table_name === "accounts") || tables.find(t => t.table_name === "customers") || tables[0];
                if (defaultTable) {
                    selectConsistencyTable.value = defaultTable.table_name;
                    handleConsistencyTableChange();
                }
            }
        } catch (err) {
            console.error("Failed to load tables for consistency check:", err);
        }
    }

    async function handleConsistencyTableChange() {
        const srcId = selectSourceDb ? selectSourceDb.value : null;
        const tableName = selectConsistencyTable ? selectConsistencyTable.value : null;
        if (!srcId || !tableName || !selectConsistencyPk) return;

        try {
            const res = await fetch(`/api/connections/${srcId}/schema?table=${encodeURIComponent(tableName)}`);
            const data = await res.json();
            if (data.status === "success") {
                const cols = data.schema.columns || [];
                const pks = data.schema.primary_keys || [];
                selectConsistencyPk.innerHTML = cols.map(c => `
                    <option value="${escapeHtml(c.name)}" ${pks.includes(c.name) ? 'selected' : ''}>
                        ${escapeHtml(c.name)} ${pks.includes(c.name) ? '(PK)' : ''}
                    </option>
                `).join("");
            }
        } catch (err) {
            console.error("Failed to load schema for PK detection:", err);
        }
    }

    if (btnRunConsistencyCheck) {
        btnRunConsistencyCheck.addEventListener("click", async () => {
            const srcId = selectSourceDb.value;
            const tgtId = selectTargetDb.value;
            const tableName = selectConsistencyTable.value;
            const pk = selectConsistencyPk.value;

            if (!srcId || !tgtId || !tableName) {
                alert("Please select a Source Database, Target Database, and Table to compare.");
                return;
            }

            btnRunConsistencyCheck.disabled = true;
            btnRunConsistencyCheck.innerHTML = `<span class="spinner-sm"></span> Auditing Consistency...`;

            try {
                const res = await fetch("/api/monitor/check", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        source_conn_id: srcId,
                        target_conn_id: tgtId,
                        table_name: tableName,
                        primary_key: pk
                    })
                });
                const data = await res.json();
                if (data.status === "success") {
                    currentConsistencyReport = data.report;
                    renderConsistencyResults(data.report);
                    showToast(`Consistency check completed! Found ${data.report.total_findings} discrepancies.`, "success");
                    loadDashboardStats();
                } else {
                    alert(`Consistency check error: ${data.message}`);
                }
            } catch (err) {
                alert(`Execution error: ${err.message}`);
            } finally {
                btnRunConsistencyCheck.disabled = false;
                btnRunConsistencyCheck.innerHTML = `
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m16 3 4 4-4 4"/><path d="M20 7H4"/><path d="m8 21-4-4 4-4"/><path d="M4 17h16"/></svg>
                    Run Consistency Check
                `;
            }
        });
    }

    function renderConsistencyResults(report) {
        if (!consistencyMetricsBar || !tableConsistencyFindingsBody) return;
        consistencyMetricsBar.classList.remove("d-none");

        const sm = report.summary || {};
        const score = parseFloat(sm.consistency_score || 0).toFixed(1);

        cmScore.textContent = `${score}%`;
        cmScore.className = `stat-val ${score >= 90 ? 'text-success' : (score >= 70 ? 'text-warning' : 'text-danger')}`;
        cmTotal.textContent = sm.total_unique_records || sm.total_source_records || 0;
        cmMatching.textContent = sm.matching_count || 0;
        cmMissing.textContent = sm.missing_count || 0;
        cmExtra.textContent = sm.extra_count || 0;
        cmMismatches.textContent = sm.mismatch_count || 0;
        cmDuplicates.textContent = sm.duplicate_count || 0;

        const findings = report.findings || [];
        if (findings.length === 0) {
            tableConsistencyFindingsBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-success">
                        <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="mb-2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
                        <div class="font-weight-bold" style="font-size:16px;">100% Database Consistency Achieved!</div>
                        <div class="text-xs text-muted mt-1">All primary and replica records match perfectly. Zero missing or drifting records.</div>
                    </td>
                </tr>
            `;
            return;
        }

        tableConsistencyFindingsBody.innerHTML = findings.map((f, idx) => {
            const badgeCls = f.category === 'MISSING_IN_TARGET' ? 'badge-danger' :
                             (f.category === 'EXTRA_IN_TARGET' ? 'badge-warning' :
                             (f.category === 'DUPLICATE_RECORD' ? 'badge-purple' : 'badge-danger'));
            const categoryLabel = f.category.replace(/_/g, ' ');

            return `
                <tr>
                    <td><code>${escapeHtml(f.record_id)}</code></td>
                    <td><span class="badge-status-pill ${badgeCls}">${categoryLabel}</span></td>
                    <td><strong>${escapeHtml(f.summary)}</strong></td>
                    <td><span class="diff-val-box source">${escapeHtml(f.source_value || '--')}</span></td>
                    <td><span class="diff-val-box target">${escapeHtml(f.target_value || '--')}</span></td>
                    <td><span class="badge-status-pill badge-${f.severity === 'CRITICAL' ? 'danger' : 'warning'}">${f.severity}</span></td>
                    <td>
                        <button class="btn btn-xs btn-primary btn-resolve-finding" data-index="${idx}">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
                            Explain & Review Fix &rarr;
                        </button>
                    </td>
                </tr>
            `;
        }).join("");

        tableConsistencyFindingsBody.querySelectorAll(".btn-resolve-finding").forEach(btn => {
            btn.addEventListener("click", () => {
                const idx = parseInt(btn.dataset.index);
                openSmartResolver(findings[idx], "consistency");
            });
        });
    }

    if (btnExportConsistencyCsv) {
        btnExportConsistencyCsv.addEventListener("click", () => {
            if (currentConsistencyReport && currentConsistencyReport.audit_id) {
                window.location.href = `/api/reports/export/csv?audit_id=${currentConsistencyReport.audit_id}`;
            } else {
                window.location.href = `/api/reports/export/csv`;
            }
        });
    }

    // ===================================================================
    // 6. DATA QUALITY CHECKER CONTROLLER
    // ===================================================================
    function populateQualityDropdowns() {
        if (!selectQualityDb) return;
        const currentDb = selectQualityDb.value;
        selectQualityDb.innerHTML = `<option value="">Select database to audit...</option>` +
            cachedConnections.map(c => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join("");

        // Default to Transactions / Staging node if present
        const txConn = cachedConnections.find(c => c.name.toLowerCase().includes("transaction") || c.name.toLowerCase().includes("staging"));
        if (txConn) {
            selectQualityDb.value = txConn.id;
        } else if (currentDb) {
            selectQualityDb.value = currentDb;
        }
        handleQualityDbChange();
    }

    if (selectQualityDb) {
        selectQualityDb.addEventListener("change", handleQualityDbChange);
    }
    if (selectQualityTable) {
        selectQualityTable.addEventListener("change", handleQualityTableChange);
    }

    async function handleQualityDbChange() {
        const connId = selectQualityDb ? selectQualityDb.value : null;
        if (!connId || !selectQualityTable) return;

        try {
            const res = await fetch(`/api/connections/${connId}/tables`);
            const data = await res.json();
            if (data.status === "success") {
                const tables = data.tables || [];
                selectQualityTable.innerHTML = `<option value="">Select table...</option>` +
                    tables.map(t => `<option value="${escapeHtml(t.table_name)}">${escapeHtml(t.table_name)} (${t.row_count} rows)</option>`).join("");

                const defaultTable = tables.find(t => t.table_name.includes("transaction")) || tables[0];
                if (defaultTable) {
                    selectQualityTable.value = defaultTable.table_name;
                    handleQualityTableChange();
                }
            }
        } catch (err) {
            console.error("Failed to load tables for quality check:", err);
        }
    }

    async function handleQualityTableChange() {
        const connId = selectQualityDb ? selectQualityDb.value : null;
        const tableName = selectQualityTable ? selectQualityTable.value : null;
        if (!connId || !tableName || !selectQualityPk) return;

        try {
            const res = await fetch(`/api/connections/${connId}/schema?table=${encodeURIComponent(tableName)}`);
            const data = await res.json();
            if (data.status === "success") {
                const cols = data.schema.columns || [];
                const pks = data.schema.primary_keys || [];
                selectQualityPk.innerHTML = cols.map(c => `
                    <option value="${escapeHtml(c.name)}" ${pks.includes(c.name) ? 'selected' : ''}>
                        ${escapeHtml(c.name)} ${pks.includes(c.name) ? '(PK)' : ''}
                    </option>
                `).join("");
            }
        } catch (err) {
            console.error("Failed to load schema for quality PK:", err);
        }
    }

    if (btnRunQualityCheck) {
        btnRunQualityCheck.addEventListener("click", async () => {
            const connId = selectQualityDb.value;
            const tableName = selectQualityTable.value;
            const pk = selectQualityPk.value;

            if (!connId || !tableName) {
                alert("Please select a Database and Table to inspect for quality anomalies.");
                return;
            }

            btnRunQualityCheck.disabled = true;
            btnRunQualityCheck.innerHTML = `<span class="spinner-sm"></span> Auditing Quality...`;

            try {
                const res = await fetch("/api/quality/check", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        conn_id: connId,
                        table_name: tableName,
                        primary_key: pk
                    })
                });
                const data = await res.json();
                if (data.status === "success") {
                    currentQualityReport = data.report;
                    renderQualityResults(data.report);
                    showToast(`Quality audit complete! Score: ${data.report.quality_score}%. Found ${data.report.issues_count} anomalies.`, "success");
                    loadDashboardStats();
                } else {
                    alert(`Data quality audit error: ${data.message}`);
                }
            } catch (err) {
                alert(`Execution error: ${err.message}`);
            } finally {
                btnRunQualityCheck.disabled = false;
                btnRunQualityCheck.innerHTML = `
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/></svg>
                    Audit Quality
                `;
            }
        });
    }

    function renderQualityResults(report) {
        if (!qualityMetricsBar || !tableQualityFindingsBody) return;
        qualityMetricsBar.classList.remove("d-none");

        const sm = report.summary || {};
        const score = parseFloat(report.quality_score || 0).toFixed(1);

        qmScore.textContent = `${score}%`;
        qmScore.className = `stat-val ${score >= 90 ? 'text-success' : (score >= 70 ? 'text-warning' : 'text-danger')}`;
        qmTotal.textContent = report.total_records || 0;
        qmIssues.textContent = report.issues_count || 0;
        qmNulls.textContent = sm.null_count || 0;
        qmDups.textContent = sm.duplicate_count || 0;
        qmEmails.textContent = sm.invalid_email_count || 0;
        qmRanges.textContent = sm.range_error_count || 0;

        const issues = report.issues || [];
        if (issues.length === 0) {
            tableQualityFindingsBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center py-5 text-success">
                        <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="mb-2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
                        <div class="font-weight-bold" style="font-size:16px;">Zero Quality Anomalies Detected!</div>
                        <div class="text-xs text-muted mt-1">No NULL values, duplicate keys, invalid emails, or range violations found.</div>
                    </td>
                </tr>
            `;
            return;
        }

        tableQualityFindingsBody.innerHTML = issues.map((iss, idx) => {
            const badgeCls = iss.issue_type === 'NULL_VALUE' ? 'badge-warning' :
                             (iss.issue_type === 'DUPLICATE_IDENTIFIER' ? 'badge-danger' :
                             (iss.issue_type === 'INVALID_EMAIL' ? 'badge-amber' : 'badge-danger'));
            const isNullVal = (iss.actual_value === null || iss.actual_value === undefined || iss.actual_value === 'NULL' || iss.actual_value === '');
            const valBoxCls = isNullVal ? 'diff-val-box null-val' : 'diff-val-box target';
            return `
                <tr>
                    <td><code>${escapeHtml(iss.record_id)}</code></td>
                    <td><strong><code>${escapeHtml(iss.column_name)}</code></strong></td>
                    <td><span class="badge-status-pill ${badgeCls}">${iss.issue_type}</span></td>
                    <td><span class="${valBoxCls}">${escapeHtml(iss.actual_value || 'NULL')}</span></td>
                    <td>${escapeHtml(iss.reason)}</td>
                    <td><span class="badge-status-pill badge-${iss.severity === 'CRITICAL' ? 'danger' : 'warning'}">${iss.severity}</span></td>
                    <td>
                        <button class="btn btn-xs btn-primary btn-resolve-quality" data-index="${idx}">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
                            Explain & Review Fix &rarr;
                        </button>
                    </td>
                </tr>
            `;
        }).join("");

        tableQualityFindingsBody.querySelectorAll(".btn-resolve-quality").forEach(btn => {
            btn.addEventListener("click", () => {
                const idx = parseInt(btn.dataset.index);
                const iss = issues[idx];
                const findingAdapter = {
                    severity: iss.severity,
                    target_db: report.database_name,
                    target_conn_id: selectQualityDb.value,
                    explanation: iss.explanation,
                    suggested_sql: iss.explanation?.suggested_sql || `-- Correction for ${iss.column_name}`,
                    ref_id: `${iss.issue_type}_${iss.record_id}`
                };
                openSmartResolver(findingAdapter, "quality");
            });
        });
    }

    // ===================================================================
    // 7. SMART ISSUE RESOLUTION MODAL
    // ===================================================================
    function openSmartResolver(finding, contextMode) {
        currentResolvingFinding = finding;
        const expl = finding.explanation || {};

        if (resolverModalTitle) resolverModalTitle.textContent = expl.title || "Smart Anomaly Explainer & Resolver";
        if (resolverSeverityBadge) {
            resolverSeverityBadge.textContent = finding.severity || "CRITICAL";
            resolverSeverityBadge.className = `badge-status-pill ${finding.severity === 'CRITICAL' ? 'badge-danger' : 'badge-warning'}`;
        }
        if (resolverWhatHappened) resolverWhatHappened.textContent = expl.what_happened || "A consistency or quality discrepancy was detected.";
        if (resolverWhyHappened) resolverWhyHappened.textContent = expl.why_it_happened || "Caused by replication lag, dropped binlog CDC streams, or unvalidated ingestion.";
        if (resolverImpact) resolverImpact.textContent = expl.possible_impact || "Ledger reporting skews, read-replica data divergence, or downstream join failures.";
        if (resolverCorrection) resolverCorrection.textContent = expl.suggested_correction || "Execute verified remediation statement on target database to reconcile records.";
        if (resolverTargetDbName) resolverTargetDbName.textContent = finding.target_db || "Target Database";
        if (resolverSqlCode) resolverSqlCode.value = finding.suggested_sql || "";

        if (modalSmartResolver) modalSmartResolver.classList.add("active");
    }

    if (btnCloseResolverModal) {
        btnCloseResolverModal.addEventListener("click", () => {
            if (modalSmartResolver) modalSmartResolver.classList.remove("active");
        });
    }
    if (btnCancelResolver) {
        btnCancelResolver.addEventListener("click", () => {
            if (modalSmartResolver) modalSmartResolver.classList.remove("active");
        });
    }

    if (btnApplyResolution) {
        btnApplyResolution.addEventListener("click", async () => {
            if (!currentResolvingFinding) return;
            const sqlToRun = resolverSqlCode.value.trim();
            if (!sqlToRun) {
                alert("Please provide a remediation SQL statement.");
                return;
            }

            btnApplyResolution.disabled = true;
            btnApplyResolution.innerHTML = `<span class="spinner-sm"></span> Applying Fix...`;

            try {
                const res = await fetch("/api/resolution/apply", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        target_conn_id: currentResolvingFinding.target_conn_id,
                        sql_statement: sqlToRun,
                        discrepancy_ref: currentResolvingFinding.id || currentResolvingFinding.ref_id
                    })
                });
                const data = await res.json();
                if (data.status === "success") {
                    showToast(`Resolution successfully applied! Affected rows: ${data.result.rows_affected}. Logged to audit history.`, "success");
                    if (modalSmartResolver) modalSmartResolver.classList.remove("active");
                    // Refresh dashboard and history
                    loadDashboardStats();
                    loadRecentAudits();
                } else {
                    alert(`Failed to apply resolution: ${data.message}`);
                }
            } catch (err) {
                alert(`Error executing remediation: ${err.message}`);
            } finally {
                btnApplyResolution.disabled = false;
                btnApplyResolution.innerHTML = `
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>
                    Apply Resolution
                `;
            }
        });
    }

    // ===================================================================
    // 8. AUDIT HISTORY & REPORTS
    // ===================================================================
    async function loadFullAuditHistory() {
        if (!tableAuditHistoryBody) return;
        tableAuditHistoryBody.innerHTML = `<tr><td colspan="10" class="text-center py-4"><span class="spinner-sm"></span> Loading audit history...</td></tr>`;

        try {
            const res = await fetch("/api/history");
            const data = await res.json();
            if (data.status === "success") {
                cachedAuditHistory = data.history || [];
                renderAuditHistoryTable(cachedAuditHistory);
            }
        } catch (err) {
            tableAuditHistoryBody.innerHTML = `<tr><td colspan="10" class="text-center py-4 text-danger">Failed to load history: ${err.message}</td></tr>`;
        }
    }

    function renderAuditHistoryTable(audits) {
        if (!tableAuditHistoryBody) return;
        if (audits.length === 0) {
            tableAuditHistoryBody.innerHTML = `<tr><td colspan="10" class="text-center py-4 text-muted">No audit history found matching your search.</td></tr>`;
            return;
        }

        tableAuditHistoryBody.innerHTML = audits.map(a => {
            const score = parseFloat(a.consistency_score || 0).toFixed(1);
            const scoreCls = score >= 90 ? 'text-success font-weight-bold' : (score >= 70 ? 'text-warning font-weight-bold' : 'text-danger font-weight-bold');
            const badgeCls = a.audit_type === 'data_quality' ? 'badge-purple' : (a.audit_type === 'resolution_applied' ? 'badge-success' : 'badge-primary');
            const discrepanciesCount = (a.missing_count || 0) + (a.extra_count || 0) + (a.mismatch_count || 0) + (a.duplicate_count || 0);

            return `
                <tr>
                    <td><code>#${a.id}</code></td>
                    <td><span class="audit-timestamp">${a.audit_timestamp || '--'}</span></td>
                    <td><strong>${escapeHtml(a.name || 'Audit Run')}</strong></td>
                    <td><span class="badge-status-pill ${badgeCls}">${a.audit_type || 'Reconciliation'}</span></td>
                    <td><span class="font-weight-bold">${a.total_records || a.total_source || 0}</span></td>
                    <td class="text-success font-weight-bold">${a.match_count || a.matching_count || 0}</td>
                    <td class="${discrepanciesCount > 0 ? 'text-danger font-weight-bold' : ''}">${discrepanciesCount}</td>
                    <td class="${scoreCls}">${score}%</td>
                    <td><span class="badge-status-pill badge-success"><span class="status-indicator-dot online" style="width:6px;height:6px;"></span> ${a.status || 'COMPLETED'}</span></td>
                    <td>
                        <div class="d-flex gap-1 justify-content-center">
                            <a href="/api/reports/export/csv?audit_id=${a.id}" class="btn btn-xs btn-outline-primary" title="Download CSV">CSV</a>
                            <a href="/api/reports/export/printable?audit_id=${a.id}" target="_blank" class="btn btn-xs btn-outline-secondary" title="Print / PDF">Print/PDF</a>
                        </div>
                    </td>
                </tr>
            `;
        }).join("");
    }

    // Client-side Instant Filter for Audit History
    if (inputAuditSearch) {
        inputAuditSearch.addEventListener("input", () => {
            const query = inputAuditSearch.value.trim().toLowerCase();
            if (!query) {
                renderAuditHistoryTable(cachedAuditHistory);
                return;
            }
            const filtered = cachedAuditHistory.filter(a => {
                const idStr = String(a.id || "");
                const nameStr = (a.name || "").toLowerCase();
                const typeStr = (a.audit_type || "").toLowerCase();
                const timeStr = (a.audit_timestamp || "").toLowerCase();
                return idStr.includes(query) || nameStr.includes(query) || typeStr.includes(query) || timeStr.includes(query);
            });
            renderAuditHistoryTable(filtered);
        });
    }

    if (btnExportLatestCsv) {
        btnExportLatestCsv.addEventListener("click", () => {
            window.location.href = "/api/reports/export/csv";
        });
    }
    if (btnPrintLatestPdf) {
        btnPrintLatestPdf.addEventListener("click", () => {
            window.open("/api/reports/export/printable", "_blank");
        });
    }

    // ===================================================================
    // 9. SIMULATION & DEMONSTRATION UTILITIES
    // ===================================================================
    if (sidebarBtnSimulateDrift) {
        sidebarBtnSimulateDrift.addEventListener("click", async () => {
            sidebarBtnSimulateDrift.disabled = true;
            try {
                const res = await fetch("/api/simulate-drift", { method: "POST" });
                const data = await res.json();
                if (data.status === "success") {
                    showToast(data.message, "warning");
                    // Automatically switch to Consistency view to run check
                    switchView("view-consistency");
                    if (selectConsistencyTable) selectConsistencyTable.value = "accounts";
                    handleConsistencyTableChange();
                } else {
                    alert(`Simulation error: ${data.message}`);
                }
            } catch (err) {
                alert(`Error: ${err.message}`);
            } finally {
                sidebarBtnSimulateDrift.disabled = false;
            }
        });
    }

    if (sidebarBtnResetDemo) {
        sidebarBtnResetDemo.addEventListener("click", async () => {
            if (!confirm("Reset all 3 bank databases back to their default pristine states?")) return;
            sidebarBtnResetDemo.disabled = true;
            try {
                const res = await fetch("/api/reset-demo", { method: "POST" });
                const data = await res.json();
                if (data.status === "success") {
                    showToast(data.message, "success");
                    loadConnections();
                    loadDashboardStats();
                    loadRecentAudits();
                } else {
                    alert(`Reset error: ${data.message}`);
                }
            } catch (err) {
                alert(`Error: ${err.message}`);
            } finally {
                sidebarBtnResetDemo.disabled = false;
            }
        });
    }

    // Utility: HTML Escape
    function escapeHtml(str) {
        if (str === null || str === undefined) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // ===================================================================
    // INITIALIZATION
    // ===================================================================
    window.chainGuardSwitchView = switchView;
    window.chainGuardShowToast = showToast;
    window.chainGuardGetConnections = () => cachedConnections;

    loadConnections();
    loadDashboardStats();
    loadRecentAudits();

    // Optional URL query deep-linking (?view=view-consistency&autorun=1)
    const urlParams = new URLSearchParams(window.location.search);
    const initialView = urlParams.get("view");
    if (initialView && document.getElementById(initialView)) {
        setTimeout(() => {
            switchView(initialView);
            if (urlParams.get("autorun") === "1") {
                setTimeout(() => {
                    if (initialView === "view-consistency") btnRunConsistencyCheck?.click();
                    else if (initialView === "view-quality") btnRunQualityCheck?.click();
                }, 400);
            }
        }, 350);
    }
});
