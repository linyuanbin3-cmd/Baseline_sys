(function () {
  let pageData = window.BASELINE_V2_DATA || {};
  const chartInstances = [];
  let didInit = false;
  let currentPage = 1;
  let pageSize = 20;
  let tableFilterMode = false;
  let activeFilterKey = "";
  let activeViewTab = "";
  const tableColumnFilters = {};

  window.baselineV2Charts = chartInstances;
  window.baselineV2ChartCount = 0;
  window.baselineV2ChartStore = { instances: chartInstances, count: 0 };

  const page = document.querySelector(".bv2-page");
  const machineCode = page?.dataset.machineCode || pageData.machine_code;
  const sheetCode = page?.dataset.sheetCode || pageData.sheet_code;
  const apiBase = `/baseline/api/${machineCode}/${sheetCode}`;
  const formulaFunctions = ["MAX", "MIN", "RANGE", "AVERAGE", "AVG", "SUM", "COUNT"];

  function syncChartStore() {
    if (!window.echarts) return;
    const instances = Array.from(document.querySelectorAll(".bv2-chart"))
      .map((container) => window.echarts.getInstanceByDom(container))
      .filter(Boolean);
    window.baselineV2Charts = instances;
    window.baselineV2ChartCount = instances.length;
    window.baselineV2ChartStore.instances = instances;
    window.baselineV2ChartStore.count = instances.length;
  }

  function getNumber(value, fallback) {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : fallback;
  }

  function getAxisBounds(chartData) {
    if (Number.isFinite(Number(chartData.y_min)) && Number.isFinite(Number(chartData.y_max))) {
      return { min: Number(chartData.y_min), max: Number(chartData.y_max) };
    }
    if (Number.isFinite(Number(chartData.lower)) && Number.isFinite(Number(chartData.upper))) {
      return {
        min: Math.floor((Number(chartData.lower) - 20) / 10) * 10,
        max: Math.ceil((Number(chartData.upper) + 20) / 10) * 10,
      };
    }
    const values = Array.isArray(chartData.values) ? chartData.values.map(Number).filter(Number.isFinite) : [];
    if (!values.length) return { min: 0, max: 1 };
    const minValue = Math.min(...values);
    const maxValue = Math.max(...values);
    const padding = Math.max((maxValue - minValue) * 0.2, 1);
    return { min: Math.floor(minValue - padding), max: Math.ceil(maxValue + padding) };
  }

  function buildMarkLines(chartData) {
    if (Array.isArray(chartData.mark_lines) && chartData.mark_lines.length) {
      return chartData.mark_lines.map((line) => ({
        name: line.name,
        yAxis: getNumber(line.value, 0),
        lineStyle: { color: line.color || "#1677ff", type: "dashed", width: 1.4 },
        label: { color: line.color || "#1677ff" },
      }));
    }
    if (
      Number.isFinite(Number(chartData.upper)) &&
      Number.isFinite(Number(chartData.target)) &&
      Number.isFinite(Number(chartData.lower))
    ) {
      return [
        { name: "Upper", yAxis: chartData.upper, lineStyle: { color: "#FF3B30", type: "dashed", width: 1.4 }, label: { color: "#FF3B30" } },
        { name: "Target", yAxis: chartData.target, lineStyle: { color: "#1677ff", type: "dashed", width: 1.5 }, label: { color: "#1677ff" } },
        { name: "Lower", yAxis: chartData.lower, lineStyle: { color: "#34C759", type: "dashed", width: 1.4 }, label: { color: "#16813A" } },
      ];
    }
    return [];
  }

  function formatAxisLabel(value, format, decimals = 2) {
    const places = Math.max(0, Math.min(parsePositiveInteger(decimals, 2), 8));
    if (format === "integer") return Math.round(Number(value)).toString();
    if (format === "percentage") return `${Number(value).toFixed(places)}%`;
    return Number(value).toFixed(places).replace(/\.?0+$/, "");
  }

  function formatChartValue(value, chartData) {
    const raw = value && typeof value === "object" ? value.value : value;
    return formatAxisLabel(raw, chartData.format, chartData.decimals);
  }

  function chartSeriesData(chartData) {
    const remarks = Array.isArray(chartData.remarks) ? chartData.remarks : [];
    return (chartData.values || []).map((value, index) => {
      const remark = remarks[index] || "";
      return remark ? { value, remark } : value;
    });
  }

  function buildBaselineChartOption(chartData) {
    const axisBounds = getAxisBounds(chartData);
    const markLineData = buildMarkLines(chartData);
    return {
      color: ["#1677ff"],
      backgroundColor: "transparent",
      animationDuration: 520,
      grid: { left: 58, right: 88, top: 30, bottom: 104, containLabel: false },
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(255, 255, 255, 0.96)",
        borderColor: "#E6EAF0",
        borderWidth: 1,
        textStyle: { color: "#1D1D1F", fontSize: 12 },
        axisPointer: { lineStyle: { color: "#B8C2D2" } },
        valueFormatter: (value) => formatChartValue(value, chartData),
      },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: chartData.dates || [],
        axisLine: { lineStyle: { color: "#D9E0EA" } },
        axisTick: { alignWithLabel: true },
        axisLabel: { color: "#6B7280", fontSize: 11, rotate: 45, interval: 1, margin: 18, align: "right", verticalAlign: "middle" },
      },
      yAxis: {
        type: "value",
        min: axisBounds.min,
        max: axisBounds.max,
        interval: Number.isFinite(Number(chartData.y_step)) ? Number(chartData.y_step) : undefined,
        splitLine: { lineStyle: { color: "#EEF2F7" } },
        axisLabel: { color: "#6B7280", fontSize: 11, formatter: (v) => formatAxisLabel(v, chartData.format, chartData.decimals) },
      },
      dataZoom: [
        { type: "slider", height: 18, bottom: 14, left: 58, right: 88, borderColor: "transparent", backgroundColor: "#F1F5FF", fillerColor: "rgba(22, 119, 255, 0.16)", handleSize: 14, handleStyle: { color: "#FFFFFF", borderColor: "#BFD7FF" }, showDetail: false, showDataShadow: true, textStyle: { color: "#9CA3AF" } },
        { type: "inside" },
      ],
      series: [{
        name: chartData.series_name || "AVG",
        type: "line",
        smooth: 0.35,
        symbol: "circle",
        symbolSize: 6,
        data: chartSeriesData(chartData),
        lineStyle: { width: 2.4, color: "#1677ff" },
        itemStyle: { color: "#1677ff", borderColor: "#FFFFFF", borderWidth: 2 },
        areaStyle: { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: "rgba(22,119,255,0.14)" }, { offset: 1, color: "rgba(22,119,255,0.01)" }] } },
        markLine: markLineData.length ? { symbol: "none", silent: true, label: { show: true, fontSize: 11, formatter: (params) => `${params.name}: ${formatChartValue(params.value, chartData)}`, position: "end", distance: 10 }, lineStyle: { type: "dashed", width: 1 }, data: markLineData } : undefined,
      }],
    };
  }

  function renderRemarkBadges(chart, container, chartData) {
    container.querySelectorAll(".bv2-remark-badge").forEach((node) => node.remove());
    const remarks = Array.isArray(chartData.remarks) ? chartData.remarks : [];
    const values = Array.isArray(chartData.values) ? chartData.values : [];
    remarks.forEach((remark, index) => {
      if (!remark || values[index] === undefined || values[index] === null) return;
      const point = chart.convertToPixel({ seriesIndex: 0 }, [index, values[index]]);
      if (!Array.isArray(point) || !Number.isFinite(point[0]) || !Number.isFinite(point[1])) return;
      const badge = document.createElement("span");
      badge.className = "bv2-remark-badge";
      badge.style.left = `${point[0]}px`;
      badge.style.top = `${point[1]}px`;
      badge.dataset.remark = remark;
      badge.setAttribute("aria-label", remark);
      container.appendChild(badge);
    });
  }

  function scheduleRemarkBadges(chart, container, chartData) {
    window.requestAnimationFrame(() => renderRemarkBadges(chart, container, chartData));
  }

  function renderCharts() {
    if (!window.echarts || !Array.isArray(pageData.charts)) return;
    chartInstances.splice(0).forEach((chart) => chart.dispose());
    const grid = document.querySelector(".bv2-chart-grid");
    if (!grid) return;
    grid.dataset.layout = pageData.chart_layout || "2";
    grid.innerHTML = pageData.charts.map((chart) => `
      <article class="bv2-chart-card">
        <div class="bv2-chart-card__header">
          <h3>${escapeHtml(chart.title)}</h3>
          <button class="bv2-more-button" type="button" data-chart-config-shortcut data-chart-id="${escapeAttr(chart.id)}" aria-label="${escapeHtml(chart.title)} 更多操作">...</button>
        </div>
        <div class="bv2-chart" id="chart-${escapeAttr(chart.id)}"></div>
      </article>
    `).join("");
    grid.querySelectorAll("[data-chart-config-shortcut]").forEach((button) => {
      button.addEventListener("click", () => chartConfigModal(button.dataset.chartId || ""));
    });
    pageData.charts.forEach((chartData) => {
      const container = document.getElementById(`chart-${chartData.id}`);
      if (!container) return;
      const chart = window.echarts.init(container);
      chart.setOption(buildBaselineChartOption(chartData));
      scheduleRemarkBadges(chart, container, chartData);
      chart.on("finished", () => scheduleRemarkBadges(chart, container, chartData));
      chart.on("dataZoom", () => scheduleRemarkBadges(chart, container, chartData));
      chartInstances.push(chart);
    });
    syncChartStore();
    window.setTimeout(() => {
      chartInstances.forEach((chart) => chart.resize());
      syncChartStore();
      pageData.charts.forEach((chartData) => {
        const container = document.getElementById(`chart-${chartData.id}`);
        const chart = container ? window.echarts.getInstanceByDom(container) : null;
        if (chart && container) scheduleRemarkBadges(chart, container, chartData);
      });
    }, 100);
  }

  function renderSummary() {
    const container = document.querySelector(".bv2-summary-chips");
    if (!container) return;
    container.innerHTML = (pageData.summary_chips || []).map((chip) => `
      <span class="bv2-summary-chip">
        <span>${escapeHtml(chip.label)}</span>
        <strong class="${chip.status ? "bv2-summary-chip__status" : ""}">${escapeHtml(chip.value)}</strong>
      </span>
    `).join("");
  }

  function renderViewTabs() {
    let container = document.querySelector(".bv2-view-tabs");
    const filterbar = document.querySelector(".bv2-filterbar");
    if (!container) {
      container = document.createElement("section");
      container.className = "bv2-view-tabs";
      container.setAttribute("aria-label", "数据视图");
      filterbar?.parentNode?.insertBefore(container, filterbar);
    }
    const tabs = pageData.view_tabs || [];
    activeViewTab = pageData.active_view_tab || activeViewTab || tabs.find((tab) => tab.default)?.id || tabs[0]?.id || "";
    container.innerHTML = tabs.map((tab) => `
      <button class="bv2-view-tab ${tab.id === activeViewTab ? "is-active" : ""}" type="button" data-view-tab="${escapeAttr(tab.id)}">${escapeHtml(tab.label)}</button>
    `).join("");
    container.querySelectorAll("[data-view-tab]").forEach((button) => {
      button.addEventListener("click", () => {
        activeViewTab = button.dataset.viewTab || "";
        refreshData();
      });
    });
  }

  function renderTable() {
    const table = document.querySelector(".bv2-table");
    if (!table) return;
    const columns = pageData.table_columns || [];
    const rows = filteredTableRows();
    const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
    currentPage = Math.min(Math.max(1, currentPage), totalPages);
    const pageRows = rows.slice((currentPage - 1) * pageSize, currentPage * pageSize);
    table.classList.toggle("bv2-table--fit", columns.length <= 15);
    table.classList.toggle("bv2-table--scroll", columns.length > 15);
    table.style.setProperty("--bv2-data-columns", String(Math.min(Math.max(columns.length, 1), 15)));
    table.querySelector("thead").innerHTML = `
      <tr>
        <th class="bv2-table-check-cell">${checkboxMarkup("bv2SelectAllRows", "全选", "data-select-all-rows")}</th>
        ${columns.map((col) => tableHeaderMarkup(col)).join("")}
        <th>操作</th>
      </tr>
    `;
    table.querySelector("tbody").innerHTML = pageRows.map((row) => `
      <tr data-row-id="${escapeAttr(row.id)}">
        <td class="bv2-table-check-cell">${checkboxMarkup(`bv2Row-${row.id}`, "选择行", `data-select-row value="${escapeAttr(row.id)}"`)}</td>
        ${columns.map((col) => `<td>${escapeHtml(row[col.key] ?? "")}</td>`).join("")}
        <td><button class="bv2-table-action" type="button" data-edit-row data-row-id="${escapeAttr(row.id)}">编辑</button><button class="bv2-table-action bv2-table-action--danger" type="button" data-delete-row data-row-id="${escapeAttr(row.id)}">删除</button></td>
      </tr>
    `).join("");
    table.classList.toggle("bv2-table--filtering", tableFilterMode);
    bindTableFilterControls();
    bindTableSelection();
    renderPagination(rows.length, totalPages);
  }

  function filteredTableRows() {
    const rows = pageData.rows || [];
    return rows.filter((row) => Object.entries(tableColumnFilters).every(([key, value]) => {
      if (value === undefined || value === null || value === "") return true;
      return String(row[key] ?? "") === String(value);
    }));
  }

  function columnFilterOptions(key) {
    const values = Array.from(new Set((pageData.rows || [])
      .map((row) => row[key])
      .filter((value) => value !== undefined && value !== null && String(value) !== "")
      .map((value) => String(value))))
      .sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }));
    return [{ value: "", label: "All" }, ...values.map((value) => ({ value, label: value }))];
  }

  function tableHeaderMarkup(col) {
    if (!tableFilterMode) return `<th>${escapeHtml(col.label)}</th>`;
    const isFiltered = Boolean(tableColumnFilters[col.key]);
    return `
      <th>
        <button class="bv2-filter-head ${isFiltered ? "is-filtered" : ""}" type="button" data-filter-key="${escapeAttr(col.key)}" aria-label="${escapeAttr(col.label)} filter">
          <span>${escapeHtml(col.label)}</span>
          <span class="bv2-filter-caret" aria-hidden="true"></span>
        </button>
      </th>
    `;
  }

  function bindTableFilterControls() {
    document.querySelectorAll("[data-filter-key]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        openTableFilterMenu(button.dataset.filterKey, button);
      });
    });
  }

  function openTableFilterMenu(key, anchor) {
    if (!key || !anchor) return;
    if (activeFilterKey === key && document.querySelector(".bv2-filter-menu")) {
      closeTableFilterMenu();
      return;
    }
    closeTableFilterMenu();
    activeFilterKey = key;
    const activeValue = String(tableColumnFilters[key] || "");
    const menu = document.createElement("div");
    menu.className = "bv2-filter-menu";
    menu.dataset.filterMenu = key;
    menu.innerHTML = columnFilterOptions(key).map((option) => `
      <button class="bv2-filter-menu__option ${String(option.value) === activeValue ? "is-active" : ""}" type="button" data-filter-value="${escapeAttr(option.value)}">
        <span>${escapeHtml(option.label)}</span>
      </button>
    `).join("");
    document.body.appendChild(menu);
    positionTableFilterMenu(menu, anchor);
    menu.querySelectorAll("[data-filter-value]").forEach((option) => {
      option.addEventListener("click", (event) => {
        event.stopPropagation();
        const value = option.dataset.filterValue || "";
        if (value) {
          tableColumnFilters[key] = value;
        } else {
          delete tableColumnFilters[key];
        }
        currentPage = 1;
        closeTableFilterMenu();
        renderTable();
      });
    });
  }

  function positionTableFilterMenu(menu, anchor) {
    const rect = anchor.getBoundingClientRect();
    const width = Math.min(220, Math.max(150, rect.width + 44));
    const left = Math.min(window.innerWidth - width - 12, Math.max(12, rect.left));
    const top = Math.min(window.innerHeight - 80, rect.bottom + 8);
    menu.style.width = `${width}px`;
    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
  }

  function closeTableFilterMenu() {
    document.querySelectorAll(".bv2-filter-menu").forEach((menu) => menu.remove());
    activeFilterKey = "";
  }

  function setTableFilterMode(enabled) {
    tableFilterMode = enabled;
    closeTableFilterMenu();
    if (!enabled) {
      Object.keys(tableColumnFilters).forEach((key) => delete tableColumnFilters[key]);
    }
    currentPage = 1;
    updateTableFilterButton();
    renderTable();
  }

  function updateTableFilterButton() {
    const button = document.getElementById("bv2TableFilterButton");
    if (!button) return;
    button.textContent = tableFilterMode ? "取消" : "筛选";
    button.classList.toggle("is-active", tableFilterMode);
  }

  function renderPagination(totalRows, totalPages) {
    const pagination = document.querySelector(".bv2-pagination");
    if (!pagination) return;
    const totalLabel = pageData.pagination?.total_label || `${totalRows} records`;
    const options = pageData.pagination?.page_size_options || ["20 / page", "50 / page", "100 / page"];
    const pages = Array.from({ length: totalPages }, (_, index) => index + 1)
      .filter((page) => totalPages <= 7 || page === 1 || page === totalPages || Math.abs(page - currentPage) <= 2);
    pagination.innerHTML = `
      <span>${escapeHtml(totalLabel)}</span>
      <div class="bv2-page-numbers">
        <button type="button" data-page-nav="prev" ${currentPage <= 1 ? "disabled" : ""}>上一页</button>
        ${pages.map((page, index) => {
          const previous = pages[index - 1];
          const gap = previous && page - previous > 1 ? `<span class="bv2-page-ellipsis">...</span>` : "";
          return `${gap}<button type="button" data-page="${page}" class="${page === currentPage ? "is-active" : ""}">${page}</button>`;
        }).join("")}
        <button type="button" data-page-nav="next" ${currentPage >= totalPages ? "disabled" : ""}>下一页</button>
      </div>
      <label>
        <select aria-label="每页条数" data-page-size>
          ${options.map((option) => {
            const value = parsePageSize(option);
            return `<option value="${value}" ${value === pageSize ? "selected" : ""}>${escapeHtml(option)}</option>`;
          }).join("")}
        </select>
      </label>
    `;
    pagination.querySelectorAll("[data-page]").forEach((button) => {
      button.addEventListener("click", () => {
        currentPage = parsePositiveInteger(button.dataset.page, currentPage);
        renderTable();
      });
    });
    pagination.querySelector("[data-page-nav='prev']")?.addEventListener("click", () => {
      currentPage -= 1;
      renderTable();
    });
    pagination.querySelector("[data-page-nav='next']")?.addEventListener("click", () => {
      currentPage += 1;
      renderTable();
    });
    pagination.querySelector("[data-page-size]")?.addEventListener("change", (event) => {
      pageSize = parsePageSize(event.currentTarget.value);
      currentPage = 1;
      renderTable();
    });
  }

  function parsePageSize(value) {
    const parsed = Number(String(value || "").match(/\d+/)?.[0]);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : 20;
  }
  function checkboxMarkup(id, label, attrs = "") {
    return `
      <label class="bv2-check" title="${escapeAttr(label)}">
        <input id="${escapeAttr(id)}" class="bv2-check__input" type="checkbox" ${attrs}>
        <span class="bv2-check__box" aria-hidden="true"></span>
      </label>
    `;
  }

  function selectedRowIds() {
    return Array.from(document.querySelectorAll("[data-select-row]:checked")).map((input) => input.value);
  }

  function updateBulkDeleteState() {
    const selected = selectedRowIds();
    const rows = Array.from(document.querySelectorAll("[data-select-row]"));
    const selectAll = document.querySelector("[data-select-all-rows]");
    const bulk = document.getElementById("bv2BulkDeleteButton");
    if (bulk) {
      bulk.disabled = selected.length === 0;
      bulk.hidden = selected.length === 0;
      bulk.textContent = selected.length ? `删除选中 (${selected.length})` : "删除选中";
    }
    if (selectAll) {
      selectAll.checked = rows.length > 0 && selected.length === rows.length;
      selectAll.indeterminate = selected.length > 0 && selected.length < rows.length;
    }
  }

  function bindTableSelection() {
    const selectAll = document.querySelector("[data-select-all-rows]");
    selectAll?.addEventListener("change", () => {
      document.querySelectorAll("[data-select-row]").forEach((input) => {
        input.checked = selectAll.checked;
      });
      updateBulkDeleteState();
    });
    document.querySelectorAll("[data-select-row]").forEach((input) => {
      input.addEventListener("change", updateBulkDeleteState);
    });
    document.querySelectorAll("[data-delete-row]").forEach((button) => {
      button.addEventListener("click", () => confirmDeleteRows([button.dataset.rowId]));
    });
    document.querySelectorAll("[data-edit-row]").forEach((button) => {
      button.addEventListener("click", () => editRecordModal(button.dataset.rowId));
    });
    const bulk = document.getElementById("bv2BulkDeleteButton");
    if (bulk) bulk.onclick = () => confirmDeleteRows(selectedRowIds());
    updateBulkDeleteState();
  }
  function confirmDeleteRows(ids) {
    const cleanIds = (ids || []).filter(Boolean);
    if (!cleanIds.length) return toast("请选择要删除的记录");
    openModal("确认删除记录", `
      <div class="bv2-delete-confirm">
        <p>删除选中的 ${cleanIds.length} 条记录后不可恢复。是否继续？</p>
      </div>
    `, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--danger" type="button" id="bv2ConfirmDeleteRows">确认删除</button>
    `);
    document.getElementById("bv2ConfirmDeleteRows").addEventListener("click", async () => {
      const res = await fetch(`${apiBase}/records`, { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ids: cleanIds }) });
      const json = await res.json();
      if (!res.ok || !json.ok) return toast(json.error || "记录删除失败");
      applyPageData(json.page_data);
      closeModal();
      toast(`已删除 ${json.deleted} 条记录`);
    });
  }

  function applyPageData(nextData) {
    closeTableFilterMenu();
    pageData = nextData;
    window.BASELINE_V2_DATA = nextData;
    activeViewTab = nextData.active_view_tab || activeViewTab;
    renderViewTabs();
    renderCharts();
    renderSummary();
    renderTable();
  }

  function getFilters() {
    const filterbar = document.querySelector(".bv2-filterbar");
    const selects = Array.from(filterbar?.querySelectorAll("select") || []);
    const dateInput = filterbar?.querySelector("input[readonly]");
    const searchInput = filterbar?.querySelector('input[type="search"]');
    const groupSelect = selects.find((select) => !/axis|杞/.test(select.getAttribute("aria-label") || ""));
    const axisSelect = selects.find((select) => /axis|杞/.test(select.getAttribute("aria-label") || ""));
    return {
      recipe: groupSelect?.value || "",
      y_axis_mode: normalizeYAxisMode(axisSelect?.value || ""),
      date_range: dateInput?.value || "",
      search: searchInput?.value || "",
      view_tab: activeViewTab || pageData.active_view_tab || "",
    };
  }

  function normalizeYAxisMode(value) {
    return value === "Unified" || value === "统一" ? "unified" : "independent";
  }

  async function refreshData() {
    currentPage = 1;
    const params = new URLSearchParams(getFilters());
    const res = await fetch(`${apiBase}/data?${params.toString()}`);
    const json = await res.json();
    applyPageData(json);
  }

  function renderColumnConfigForm(columns) {
    const form = document.getElementById("bv2ColumnConfigForm");
    if (!form) return;
    const sorted = [...columns].sort((a, b) => Number(a.order || 999) - Number(b.order || 999));
    form.innerHTML = `
      ${sorted.map((col, idx) => columnConfigRow(col, idx)).join("")}
      <div class="bv2-config-actions">
        <button class="bv2-button" type="button" id="bv2AddColumn">添加新列</button>
        <button class="bv2-button" type="button" id="bv2AddCalculated">添加计算列</button>
      </div>
    `;
    bindColumnConfigControls();
  }

  function openModal(title, body, footer) {
    document.getElementById("bv2ModalTitle").textContent = title;
    document.getElementById("bv2ModalBody").innerHTML = body;
    document.getElementById("bv2ModalFooter").innerHTML = footer;
    document.getElementById("bv2Modal").hidden = false;
  }

  function closeModal() {
    document.getElementById("bv2Modal").hidden = true;
  }

  function toast(message) {
    const node = document.getElementById("bv2Toast");
    node.textContent = message;
    node.hidden = false;
    window.clearTimeout(toast.timer);
    toast.timer = window.setTimeout(() => { node.hidden = true; }, 2600);
  }

  function addRecordModal() {
    const fields = (pageData.all_columns || pageData.table_columns || []).filter((col) => col.type !== "calculated");
    openModal("新增记录", `
      <form id="bv2AddRecordForm" class="bv2-form-grid">
        ${fields.map((col) => fieldMarkup(col)).join("")}
      </form>
    `, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--primary" type="submit" form="bv2AddRecordForm">保存</button>
    `);
    document.getElementById("bv2AddRecordForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
      const res = await fetch(`${apiBase}/records`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const json = await res.json();
      if (!res.ok || !json.ok) return toast(json.error || "新增失败");
      applyPageData(json.page_data);
      closeModal();
      toast("记录已新增");
    });
  }

  function editRecordModal(rowId) {
    const row = (pageData.rows || []).find((item) => String(item.id) === String(rowId));
    if (!row) return toast("记录不存在，请刷新后重试");
    const fields = (pageData.all_columns || pageData.table_columns || []).filter((col) => col.type !== "calculated");
    openModal("编辑记录", `
      <form id="bv2EditRecordForm" class="bv2-form-grid">
        ${fields.map((col) => fieldMarkup(col, row[col.key] ?? "")).join("")}
      </form>
    `, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--primary" type="submit" form="bv2EditRecordForm">保存</button>
    `);
    document.getElementById("bv2EditRecordForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
      const res = await fetch(`${apiBase}/records/${encodeURIComponent(rowId)}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const json = await res.json();
      if (!res.ok || !json.ok) return toast(json.error || "保存失败");
      applyPageData(json.page_data);
      closeModal();
      toast("记录已保存");
    });
  }
  function fieldMarkup(col, value = "") {
    const inputType = col.type === "date" ? "date" : col.type === "number" || col.type === "percentage" ? "number" : "text";
    const step = inputType === "number" ? ' step="any"' : "";
    return `<div class="bv2-form-field"><label>${escapeHtml(col.label)}</label><input name="${escapeAttr(col.key)}" type="${inputType}" value="${escapeAttr(value)}"${step}></div>`;
  }
  function selectMarkup(name, options, value, className = "") {
    return `
      <div class="bv2-select-wrap ${className}">
        <select class="bv2-select" name="${escapeAttr(name)}">
          ${options.map((option) => {
            const optionValue = typeof option === "object" ? option.value : option;
            const optionLabel = typeof option === "object" ? option.label : option;
            return `<option value="${escapeAttr(optionValue)}" ${String(optionValue) === String(value) ? "selected" : ""}>${escapeHtml(optionLabel)}</option>`;
          }).join("")}
        </select>
      </div>
    `;
  }

  function exportCurrent() {
    const params = new URLSearchParams(getFilters());
    window.location.href = `${apiBase}/export?${params.toString()}`;
  }

  function importModal() {
    openModal("导入", `
      <form id="bv2ImportForm" class="bv2-form-field">
        <label>CSV 或 Excel 文件</label>
        <input type="file" name="file" accept=".csv,.xlsx" required>
      </form>
      <div id="bv2ImportPreview"></div>
    `, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--primary" type="submit" form="bv2ImportForm">解析预览</button>
    `);
    document.getElementById("bv2ImportForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const fd = new FormData(event.currentTarget);
      const res = await fetch(`${apiBase}/import/preview`, { method: "POST", body: fd });
      const json = await res.json();
      if (!res.ok || !json.ok) return toast(json.error || "导入解析失败");
      renderImportPreview(json);
    });
  }

  function renderImportPreview(preview) {
    const previewNode = document.getElementById("bv2ImportPreview");
    const columns = Object.keys(preview.rows[0] || {});
    previewNode.innerHTML = `
      ${preview.duplicates?.length ? `<div class="bv2-inline-alert">检测到 ${preview.duplicates.length} 条重复记录，请确认是否覆盖。</div>` : ""}
      <div class="bv2-import-preview"><table><thead><tr>${columns.map((c) => `<th>${escapeHtml(c)}</th>`).join("")}</tr></thead>
      <tbody>${preview.rows.map((row) => `<tr>${columns.map((c) => `<td>${escapeHtml(row[c] ?? "")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
    `;
    document.getElementById("bv2ModalFooter").innerHTML = `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      ${preview.duplicates?.length ? `<button class="bv2-button" type="button" id="bv2ConfirmImportSkip">不覆盖导入</button>` : ""}
      <button class="bv2-button bv2-button--primary" type="button" id="bv2ConfirmImport">${preview.duplicates?.length ? "确认覆盖" : "确认导入"}</button>
    `;
    const confirm = async (overwrite) => {
      const res = await fetch(`${apiBase}/import/confirm`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token: preview.token, overwrite }) });
      const json = await res.json();
      if (!res.ok || !json.ok) return toast(json.error || "导入失败");
      applyPageData(json.page_data);
      closeModal();
      toast(`已导入 ${json.written} 条记录`);
    };
    document.getElementById("bv2ConfirmImport")?.addEventListener("click", () => confirm(true));
    document.getElementById("bv2ConfirmImportSkip")?.addEventListener("click", () => confirm(false));
  }

  async function columnConfigModal() {
    const res = await fetch(`${apiBase}/config/columns`);
    const json = await res.json();
    const columns = json.config.columns || [];
    openModal("列配置", `<form id="bv2ColumnConfigForm" class="bv2-config-list"></form>`, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--primary" type="submit" form="bv2ColumnConfigForm">保存</button>
    `);
    renderColumnConfigForm(columns);
    document.getElementById("bv2ColumnConfigForm").addEventListener("submit", saveColumnConfig);
  }

  function bindColumnConfigControls() {
    ensureFormulaSuggestions();
    document.getElementById("bv2AddColumn")?.addEventListener("click", () => {
      const list = document.getElementById("bv2ColumnConfigForm");
      const idx = list.querySelectorAll(".bv2-config-row").length;
      const key = nextColumnKey("custom");
      list.querySelector(".bv2-config-actions").insertAdjacentHTML("beforebegin", columnConfigRow({ key, label: "New Column", type: "text", visible: true, export: true, order: idx + 1 }, idx));
      bindColumnDeleteButton(list.querySelector(`[data-field-key="${CSS.escape(key)}"] [data-delete-column]`));
    });
    document.getElementById("bv2AddCalculated")?.addEventListener("click", () => {
      const list = document.getElementById("bv2ColumnConfigForm");
      const idx = list.querySelectorAll(".bv2-config-row").length;
      const key = nextColumnKey("calc");
      list.querySelector(".bv2-config-actions").insertAdjacentHTML("beforebegin", columnConfigRow({ key, label: "Calculated", type: "calculated", formula: "1+1", visible: true, export: true, order: idx + 1 }, idx));
      bindColumnDeleteButton(list.querySelector(`[data-field-key="${CSS.escape(key)}"] [data-delete-column]`));
    });
    document.querySelectorAll("[data-delete-column]").forEach((button) => {
      bindColumnDeleteButton(button);
    });
    document.querySelectorAll("#bv2ColumnConfigForm .bv2-order-input").forEach((input) => {
      input.addEventListener("input", debounce(() => sortColumnConfigRows(input.closest(".bv2-config-row")), 300));
      input.addEventListener("change", () => sortColumnConfigRows(input.closest(".bv2-config-row")));
      input.addEventListener("blur", () => sortColumnConfigRows(input.closest(".bv2-config-row")));
    });
    document.querySelectorAll("#bv2ColumnConfigForm [name='formula']").forEach((input) => {
      input.dataset.formulaInput = "true";
      input.setAttribute("list", "bv2FormulaFunctions");
      input.setAttribute("placeholder", "MAX(t,b,l,r,c)");
      input.value = normalizeFormulaFunctions(input.value);
      input.addEventListener("input", () => updateFormulaSuggestions(input.value));
      input.addEventListener("blur", () => {
        input.value = normalizeFormulaFunctions(input.value);
      });
    });
  }

  function bindColumnDeleteButton(button) {
    button?.addEventListener("click", () => {
      const row = button.closest(".bv2-config-row");
      confirmDeleteColumn(row);
    });
  }

  function nextColumnKey(prefix) {
    const existing = new Set(Array.from(document.querySelectorAll("#bv2ColumnConfigForm .bv2-config-row [name='key']")).map((input) => input.value));
    let index = document.querySelectorAll("#bv2ColumnConfigForm .bv2-config-row").length + 1;
    let key = `${prefix}_${index}`;
    while (existing.has(key)) {
      index += 1;
      key = `${prefix}_${index}`;
    }
    return key;
  }

  function sortColumnConfigRows(movedRow = null) {
    const form = document.getElementById("bv2ColumnConfigForm");
    const actions = form?.querySelector(".bv2-config-actions");
    if (!form || !actions) return;
    const currentRows = Array.from(form.querySelectorAll(".bv2-config-row"));
    const rows = normalizeColumnOrder(currentRows, movedRow);
    rows.forEach((row) => form.insertBefore(row, actions));
  }

  function normalizeColumnOrder(rows, movedRow = null) {
    if (!movedRow || !rows.includes(movedRow)) {
      return rows
        .sort((a, b) => readColumnRow(a).order - readColumnRow(b).order)
        .map((row, index) => {
          row.querySelector("[name='order']").value = String(index + 1);
          return row;
        });
    }
    const targetOrder = Math.max(1, Math.min(readColumnRow(movedRow).order, rows.length));
    const others = rows
      .filter((row) => row !== movedRow)
      .sort((a, b) => readColumnRow(a).order - readColumnRow(b).order);
    others.splice(targetOrder - 1, 0, movedRow);
    return others.map((row, index) => {
      row.querySelector("[name='order']").value = String(index + 1);
      return row;
    });
  }

  async function saveColumnConfig(event) {
    event.preventDefault();
    sortColumnConfigRows();
    const rows = Array.from(event.currentTarget.querySelectorAll(".bv2-config-row"));
    rows.forEach((row) => {
      const formula = row.querySelector("[name='formula']");
      if (formula) formula.value = normalizeFormulaFunctions(formula.value);
    });
    const payload = { columns: rows.map(readColumnRow).sort((a, b) => a.order - b.order), deleted_columns: pageData.deleted_columns || [] };
    const save = await fetch(`${apiBase}/config/columns`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
    const saved = await save.json();
    if (!save.ok || !saved.ok) return toast(saved.error || "列配置保存失败");
    applyPageData(saved.page_data);
    closeModal();
    toast("列配置已保存");
  }

  function columnConfigRow(col, idx) {
    return `
      <div class="bv2-config-row" data-type="${escapeAttr(col.type || "text")}" data-field-key="${escapeAttr(col.key)}" data-display-name="${escapeAttr(col.label)}">
        <div class="bv2-config-field bv2-config-field--order"><label>顺序</label><input class="bv2-order-input" name="order" type="text" inputmode="numeric" pattern="[0-9]*" value="${escapeAttr(col.order || idx + 1)}"></div>
        <div class="bv2-config-field"><label>字段</label><input name="key" value="${escapeAttr(col.key)}" ${col.system ? "readonly" : ""}></div>
        <div class="bv2-config-field"><label>显示名</label><input name="label" value="${escapeAttr(col.label)}"></div>
        <div class="bv2-config-field"><label>显示</label>${selectMarkup("visible", [{ value: "true", label: "Yes" }, { value: "false", label: "No" }], col.visible !== false ? "true" : "false", "bv2-select-wrap--compact")}</div>
        <div class="bv2-config-field"><label>导出</label>${selectMarkup("export", [{ value: "true", label: "Yes" }, { value: "false", label: "No" }], col.export !== false ? "true" : "false", "bv2-select-wrap--compact")}</div>
        <div class="bv2-config-field bv2-config-field--action">
          <button class="bv2-button bv2-button--danger bv2-column-delete-button" type="button" data-delete-column>删除</button>
        </div>
        ${col.type === "calculated" ? `<div class="bv2-config-field" style="grid-column:1/-1"><label>公式</label><input name="formula" value="${escapeAttr(col.formula || "")}"></div>` : ""}
      </div>
    `;
  }

  function ensureFormulaSuggestions(items = formulaFunctions) {
    let datalist = document.getElementById("bv2FormulaFunctions");
    if (!datalist) {
      datalist = document.createElement("datalist");
      datalist.id = "bv2FormulaFunctions";
      document.body.appendChild(datalist);
    }
    datalist.innerHTML = items.map((item) => `<option value="${escapeAttr(item)}(">${escapeHtml(item)}()</option>`).join("");
  }

  function updateFormulaSuggestions(value) {
    const token = String(value || "").match(/[A-Za-z_][A-Za-z0-9_]*$/)?.[0] || "";
    const upper = token.toUpperCase();
    const matches = formulaFunctions.filter((name) => !upper || name.includes(upper));
    ensureFormulaSuggestions(matches.length ? matches : formulaFunctions);
  }

  function normalizeFormulaFunctions(value) {
    let output = String(value || "");
    formulaFunctions
      .slice()
      .sort((a, b) => b.length - a.length)
      .forEach((name) => {
        output = output.replace(new RegExp(`\\b${name}\\s*\\(`, "gi"), `${name}(`);
      });
    return output;
  }

  function confirmDeleteColumn(row) {
    if (!row) return;
    const fieldKey = row.querySelector('[name="key"]')?.value || row.dataset.fieldKey;
    const displayName = row.querySelector('[name="label"]')?.value || row.dataset.displayName || fieldKey;
    openModal("确认删除列", `
      <div class="bv2-delete-confirm">
        <p>删除该列会同时删除该列的所有历史数据，且不可恢复。是否继续？</p>
        <dl>
          <div><dt>field_key</dt><dd>${escapeHtml(fieldKey)}</dd></div>
          <div><dt>display_name</dt><dd>${escapeHtml(displayName)}</dd></div>
        </dl>
      </div>
    `, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--danger" type="button" id="bv2ConfirmDeleteColumn">确认删除</button>
    `);
    document.getElementById("bv2ConfirmDeleteColumn").addEventListener("click", async () => {
      const res = await fetch(`${apiBase}/config/columns/${encodeURIComponent(fieldKey)}`, { method: "DELETE" });
      const json = await res.json();
      if (!res.ok || !json.ok) return toast(json.error || "列删除失败");
      applyPageData(json.page_data);
      openModal("列配置", `<form id="bv2ColumnConfigForm" class="bv2-config-list"></form>`, `
        <button class="bv2-button" type="button" data-modal-close>取消</button>
        <button class="bv2-button bv2-button--primary" type="submit" form="bv2ColumnConfigForm">保存</button>
      `);
      renderColumnConfigForm(pageData.all_columns || []);
      document.getElementById("bv2ColumnConfigForm").addEventListener("submit", saveColumnConfig);
      toast("列已删除");
    });
  }

  function readColumnRow(row) {
    const get = (name) => row.querySelector(`[name="${name}"]`)?.value || "";
    const order = parsePositiveInteger(get("order"), 999);
    return {
      key: get("key"),
      label: get("label"),
      order,
      visible: get("visible") !== "false",
      export: get("export") !== "false",
      type: row.dataset.type,
      formula: get("formula"),
    };
  }

  function parsePositiveInteger(value, fallback) {
    const digits = String(value || "").replace(/\D/g, "");
    const parsed = Number(digits);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback;
  }

  async function chartConfigModal(focusChartId = "") {
    const res = await fetch(`${apiBase}/config/charts`);
    const json = await res.json();
    const charts = json.config.charts || [];
    const singleChart = focusChartId ? charts.find((chart) => String(chart.id) === String(focusChartId)) : null;
    const visibleCharts = singleChart ? [singleChart] : charts;
    openModal("图配置", `
      <form id="bv2ChartConfigForm" class="bv2-config-list">
        ${singleChart ? "" : `<div class="bv2-form-field"><label>图表布局</label>${selectMarkup("layout", [{ value: "2", label: "2 columns" }, { value: "1", label: "1 column" }], json.config.layout === "1" ? "1" : "2")}</div>`}
      </form>
    `, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--primary" type="submit" form="bv2ChartConfigForm">保存</button>
    `);
    renderChartConfigForm(visibleCharts, { single: Boolean(singleChart) });
    document.getElementById("bv2ChartConfigForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      if (!singleChart) sortChartConfigRows();
      const editedCharts = Array.from(form.querySelectorAll(".bv2-config-row--chart")).map(readChartRow);
      const mergedCharts = singleChart
        ? charts.map((chart) => (String(chart.id) === String(singleChart.id) ? { ...chart, ...editedCharts[0], id: chart.id } : chart))
        : editedCharts.sort((a, b) => a.order - b.order);
      const payload = {
        layout: singleChart ? (json.config.layout === "1" ? "1" : "2") : form.querySelector('[name="layout"]').value,
        charts: mergedCharts,
      };
      const save = await fetch(`${apiBase}/config/charts`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const saved = await save.json();
      if (!save.ok || !saved.ok) return toast(saved.error || "图配置保存失败");
      applyPageData(saved.page_data);
      closeModal();
      toast("图配置已保存");
    });
  }

  async function tabConfigModal() {
    const res = await fetch(`${apiBase}/config/tabs`);
    const json = await res.json();
    const tabs = json.config.tabs || [];
    openModal("Tab配置", `
      <form id="bv2TabConfigForm" class="bv2-config-list"></form>
    `, `
      <button class="bv2-button" type="button" data-modal-close>取消</button>
      <button class="bv2-button bv2-button--primary" type="submit" form="bv2TabConfigForm">保存</button>
    `);
    renderTabConfigForm(tabs);
    document.getElementById("bv2TabConfigForm").addEventListener("submit", saveTabConfig);
  }

  function renderTabConfigForm(tabs) {
    const form = document.getElementById("bv2TabConfigForm");
    if (!form) return;
    const sorted = [...tabs].sort((a, b) => Number(a.order || 999) - Number(b.order || 999));
    form.innerHTML = `
      ${sorted.map((tab, idx) => tabConfigRow(tab, idx)).join("")}
      <div class="bv2-config-actions">
        <button class="bv2-button" type="button" id="bv2AddViewTab">新增Tab</button>
      </div>
    `;
    document.getElementById("bv2AddViewTab")?.addEventListener("click", () => {
      const idx = form.querySelectorAll(".bv2-config-row--tab").length;
      const tab = { id: nextTabId(), label: "New Tab", columns: [], charts: [], order: idx + 1, default: idx === 0 };
      form.querySelector(".bv2-config-actions").insertAdjacentHTML("beforebegin", tabConfigRow(tab, idx));
      bindTabRowControls(form.querySelector(`[data-id="${CSS.escape(tab.id)}"]`));
    });
    form.querySelectorAll(".bv2-config-row--tab").forEach(bindTabRowControls);
  }

  function tabConfigRow(tab, idx = 0) {
    const columns = pageData.all_columns || [];
    const charts = pageData.all_charts || [];
    const filterFields = [{ value: "", label: "None" }, ...columns.map((col) => ({ value: col.key, label: col.label }))];
    return `
      <div class="bv2-config-row bv2-config-row--tab" data-id="${escapeAttr(tab.id)}">
        <div class="bv2-tab-config-grid">
          <div class="bv2-config-field bv2-config-field--order"><label>顺序</label><input class="bv2-order-input" name="order" type="text" inputmode="numeric" pattern="[0-9]*" value="${escapeAttr(tab.order || idx + 1)}"></div>
          <div class="bv2-config-field"><label>ID</label><input name="id" value="${escapeAttr(tab.id)}"></div>
          <div class="bv2-config-field"><label>名称</label><input name="label" value="${escapeAttr(tab.label)}"></div>
          <div class="bv2-config-field"><label>默认</label>${selectMarkup("default", [{ value: "true", label: "Yes" }, { value: "false", label: "No" }], tab.default ? "true" : "false", "bv2-select-wrap--compact")}</div>
          <div class="bv2-config-field"><label>筛选字段</label>${selectMarkup("filter_field", filterFields, tab.filter_field || "")}</div>
          <div class="bv2-config-field"><label>筛选值</label><input name="filter_value" value="${escapeAttr(tab.filter_value || "")}"></div>
          <div class="bv2-config-field bv2-config-field--action"><button class="bv2-button bv2-button--danger" type="button" data-delete-tab>删除</button></div>
          <div class="bv2-config-field bv2-config-field--wide"><label>显示字段</label><div class="bv2-check-grid">${columns.map((col) => checkboxOption("columns", col.key, col.label, !tab.columns?.length || tab.columns.includes(col.key))).join("")}</div></div>
          <div class="bv2-config-field bv2-config-field--wide"><label>显示图表</label><div class="bv2-check-grid">${charts.map((chart) => checkboxOption("charts", chart.id, chart.title || chart.id, (tab.charts || []).includes(chart.id))).join("")}</div></div>
        </div>
      </div>
    `;
  }

  function checkboxOption(name, value, label, checked) {
    return `
      <label class="bv2-check-option">
        <input type="checkbox" name="${escapeAttr(name)}" value="${escapeAttr(value)}" ${checked ? "checked" : ""}>
        <span>${escapeHtml(label)}</span>
      </label>
    `;
  }

  function bindTabRowControls(row) {
    row?.querySelector("[data-delete-tab]")?.addEventListener("click", () => row.remove());
  }

  function nextTabId() {
    const existing = new Set(Array.from(document.querySelectorAll("#bv2TabConfigForm .bv2-config-row--tab")).map((row) => row.dataset.id));
    let index = existing.size + 1;
    let id = `tab_${index}`;
    while (existing.has(id)) {
      index += 1;
      id = `tab_${index}`;
    }
    return id;
  }

  async function saveTabConfig(event) {
    event.preventDefault();
    const rows = Array.from(event.currentTarget.querySelectorAll(".bv2-config-row--tab"));
    const tabs = rows.map(readTabRow).sort((a, b) => a.order - b.order);
    const save = await fetch(`${apiBase}/config/tabs`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tabs }) });
    const saved = await save.json();
    if (!save.ok || !saved.ok) return toast(saved.error || "Tab配置保存失败");
    activeViewTab = saved.page_data.active_view_tab || "";
    applyPageData(saved.page_data);
    closeModal();
    toast("Tab配置已保存");
  }

  function readTabRow(row) {
    const get = (name) => row.querySelector(`[name="${name}"]`)?.value || "";
    const checked = (name) => Array.from(row.querySelectorAll(`input[name="${name}"]:checked`)).map((input) => input.value);
    return {
      id: get("id"),
      label: get("label"),
      order: parsePositiveInteger(get("order"), 999),
      default: get("default") === "true",
      filter_field: get("filter_field"),
      filter_value: get("filter_value"),
      columns: checked("columns"),
      charts: checked("charts"),
    };
  }

  function renderChartConfigForm(charts, options = {}) {
    const form = document.getElementById("bv2ChartConfigForm");
    if (!form) return;
    const columns = (pageData.all_columns || []).filter((col) => ["date", "text", "number", "percentage", "calculated"].includes(col.type));
    const numeric = columns.filter((col) => ["number", "percentage", "calculated"].includes(col.type));
    form.querySelectorAll(".bv2-config-row--chart, .bv2-config-actions").forEach((node) => node.remove());
    const sorted = [...charts].sort((a, b) => Number(a.order || 999) - Number(b.order || 999));
    form.insertAdjacentHTML("beforeend", `
      ${sorted.map((chart, idx) => chartConfigRow(chart, columns, numeric, idx)).join("")}
      ${options.single ? "" : `<div class="bv2-config-actions bv2-config-actions--chart">
        <button class="bv2-button" type="button" id="bv2AddChart">添加图表</button>
      </div>`}
    `);
    bindChartConfigControls();
  }
  function bindChartConfigControls() {
    document.getElementById("bv2AddChart")?.addEventListener("click", () => {
      const columns = (pageData.all_columns || []).filter((col) => ["date", "text", "number", "percentage", "calculated"].includes(col.type));
      const numeric = columns.filter((col) => ["number", "percentage", "calculated"].includes(col.type));
      const form = document.getElementById("bv2ChartConfigForm");
      const idx = form.querySelectorAll(".bv2-config-row--chart").length;
      const yField = numeric[0]?.key || "";
      const chart = { id: nextChartId(), title: "New Chart", x_field: columns[0]?.key || "date", y_field: yField, format: "decimal", enabled: true, order: idx + 1 };
      form.querySelector(".bv2-config-actions").insertAdjacentHTML("beforebegin", chartConfigRow(chart, columns, numeric, idx));
      bindChartRowControls(form.querySelector(`[data-id="${CSS.escape(chart.id)}"]`));
    });
    document.querySelectorAll("#bv2ChartConfigForm .bv2-config-row--chart").forEach(bindChartRowControls);
  }

  function bindChartRowControls(row) {
    if (!row) return;
    row.querySelector("[data-delete-chart]")?.addEventListener("click", () => row.remove());
    row.querySelector("[name='order']")?.addEventListener("change", sortChartConfigRows);
    row.querySelector("[name='filter_field']")?.addEventListener("change", (event) => {
      const valueWrap = row.querySelector("[data-filter-value-wrap]");
      if (!valueWrap) return;
      valueWrap.innerHTML = `<label>Filter Value</label>${selectMarkup("filter_value", chartFilterValueOptions(event.currentTarget.value), "")}`;
    });
  }

  function nextChartId() {
    const existing = new Set(Array.from(document.querySelectorAll("#bv2ChartConfigForm .bv2-config-row--chart")).map((row) => row.dataset.id));
    let index = existing.size + 1;
    let id = `chart_${index}`;
    while (existing.has(id)) {
      index += 1;
      id = `chart_${index}`;
    }
    return id;
  }

  function sortChartConfigRows() {
    const form = document.getElementById("bv2ChartConfigForm");
    const actions = form?.querySelector(".bv2-config-actions");
    if (!form || !actions) return;
    const rows = Array.from(form.querySelectorAll(".bv2-config-row--chart"))
      .sort((a, b) => readChartRow(a).order - readChartRow(b).order);
    rows.forEach((row) => form.insertBefore(row, actions));
  }

  function chartConfigRow(chart, columns, numeric, idx = 0) {
    const options = (items) => items.map((col) => ({ value: col.key, label: col.label }));
    const filterFields = [{ value: "", label: "None" }, ...options(columns)];
    const filterValues = chartFilterValueOptions(chart.filter_field || "");
    return `
      <div class="bv2-config-row bv2-config-row--chart" data-id="${escapeAttr(chart.id)}" data-filter-field="${escapeAttr(chart.filter_field || "")}" data-filter-value="${escapeAttr(chart.filter_value ?? "")}">
        <div class="bv2-chart-config-row bv2-chart-config-row--meta">
          <div class="bv2-config-field bv2-config-field--order"><label>顺序</label><input class="bv2-order-input" name="order" type="text" inputmode="numeric" pattern="[0-9]*" value="${escapeAttr(chart.order || idx + 1)}"></div>
          <div class="bv2-config-field"><label>启用</label>${selectMarkup("enabled", [{ value: "true", label: "Yes" }, { value: "false", label: "No" }], chart.enabled === false ? "false" : "true", "bv2-select-wrap--compact")}</div>
          <div class="bv2-config-field bv2-chart-title-field"><label>标题</label><input name="title" value="${escapeAttr(chart.title)}"></div>
          <div class="bv2-config-field bv2-config-field--action"><button class="bv2-button bv2-button--danger bv2-column-delete-button" type="button" data-delete-chart>删除</button></div>
        </div>
        <div class="bv2-chart-config-row bv2-chart-config-row--fields">
          <div class="bv2-config-field"><label>X Field</label>${selectMarkup("x_field", options(columns), chart.x_field || "date")}</div>
          <div class="bv2-config-field"><label>Y Field</label>${selectMarkup("y_field", options(numeric), chart.y_field)}</div>
          <div class="bv2-config-field"><label>Y Min</label><input name="y_min" value="${escapeAttr(chart.y_min ?? "")}"></div>
          <div class="bv2-config-field"><label>Y Max</label><input name="y_max" value="${escapeAttr(chart.y_max ?? "")}"></div>
          <div class="bv2-config-field"><label>Y Step</label><input name="y_step" value="${escapeAttr(chart.y_step ?? "")}"></div>
          <div class="bv2-config-field"><label>Format</label>${selectMarkup("format", ["decimal", "integer", "percentage"], chart.format || "decimal")}</div>
          <div class="bv2-config-field"><label>Decimals</label><input name="decimals" type="number" min="0" max="8" step="1" value="${escapeAttr(chart.decimals ?? 2)}"></div>
          <div class="bv2-config-field"><label>Warning Min</label><input name="warning_min" value="${escapeAttr(chart.warning_min ?? "")}"></div>
          <div class="bv2-config-field"><label>Warning Target</label><input name="warning_target" value="${escapeAttr(chart.warning_target ?? "")}"></div>
          <div class="bv2-config-field"><label>Warning Max</label><input name="warning_max" value="${escapeAttr(chart.warning_max ?? "")}"></div>
          <div class="bv2-config-field"><label>Filter Field</label>${selectMarkup("filter_field", filterFields, chart.filter_field || "")}</div>
          <div class="bv2-config-field" data-filter-value-wrap><label>Filter Value</label>${selectMarkup("filter_value", filterValues, chart.filter_value ?? "")}</div>
        </div>
      </div>
    `;
  }

  function chartFilterValueOptions(fieldKey) {
    if (!fieldKey) return [{ value: "", label: "All" }];
    const values = Array.from(new Set((pageData.rows || [])
      .map((row) => row[fieldKey])
      .filter((value) => value !== undefined && value !== null && String(value) !== "")
      .map((value) => String(value))))
      .sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" }));
    return [{ value: "", label: "All" }, ...values.map((value) => ({ value, label: value }))];
  }

  function readChartRow(row) {
    const get = (name) => row.querySelector(`[name="${name}"]`)?.value || "";
    return {
      id: row.dataset.id,
      title: get("title"),
      enabled: get("enabled") !== "false",
      order: parsePositiveInteger(get("order"), 999),
      x_field: get("x_field"),
      y_field: get("y_field"),
      filter_field: get("filter_field"),
      filter_value: get("filter_value"),
      y_min: get("y_min"),
      y_max: get("y_max"),
      y_step: get("y_step"),
      warning_min: get("warning_min"),
      warning_target: get("warning_target"),
      warning_max: get("warning_max"),
      format: get("format"),
      decimals: parsePositiveInteger(get("decimals"), 2),
    };
  }

  function bindActions() {
    document.getElementById("bv2AddRecordButton")?.addEventListener("click", addRecordModal);
    document.getElementById("bv2ExportButton")?.addEventListener("click", exportCurrent);
    document.getElementById("bv2ImportButton")?.addEventListener("click", importModal);
    document.getElementById("bv2ColumnConfigButton")?.addEventListener("click", columnConfigModal);
    document.getElementById("bv2ChartConfigButton")?.addEventListener("click", () => chartConfigModal());
    document.getElementById("bv2TabConfigButton")?.addEventListener("click", tabConfigModal);
    document.getElementById("bv2TableFilterButton")?.addEventListener("click", () => setTableFilterMode(!tableFilterMode));
    updateTableFilterButton();
    document.querySelectorAll(".bv2-topbar .bv2-icon-button:not([data-modal-close])").forEach((button) => {
      button.addEventListener("click", () => toast(`${button.getAttribute("aria-label") || "功能"}暂未启用`));
    });
    document.querySelector(".bv2-filterbar .bv2-button")?.addEventListener("click", () => {
      document.querySelectorAll(".bv2-filterbar input").forEach((input) => { input.value = input.defaultValue || ""; });
      document.querySelectorAll(".bv2-filterbar select").forEach((select) => { select.selectedIndex = 0; });
      refreshData();
    });
    document.addEventListener("click", (event) => {
      if (event.target.closest("[data-modal-close]")) closeModal();
      if (!event.target.closest(".bv2-filter-menu") && !event.target.closest("[data-filter-key]")) closeTableFilterMenu();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeTableFilterMenu();
    });
    window.addEventListener("scroll", closeTableFilterMenu, true);
    window.addEventListener("resize", closeTableFilterMenu);
    document.querySelectorAll(".bv2-filterbar select, .bv2-filterbar input").forEach((control) => {
      control.addEventListener(control.type === "search" ? "input" : "change", debounce(refreshData, 220));
    });
  }

  function bindResize() {
    let resizeTimer = 0;
    window.addEventListener("resize", () => {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(() => chartInstances.forEach((chart) => chart.resize()), 120);
    });
  }

  function debounce(fn, delay) {
    let timer = 0;
    return () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(fn, delay);
    };
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  }

  function escapeAttr(value) {
    return escapeHtml(value);
  }

  function boot() {
    if (didInit) return;
    didInit = true;
    renderCharts();
    renderViewTabs();
    renderSummary();
    renderTable();
    bindResize();
    bindActions();
    window.setTimeout(syncChartStore, 0);
  }

  document.addEventListener("DOMContentLoaded", boot);
  if (document.readyState !== "loading") boot();
})();
