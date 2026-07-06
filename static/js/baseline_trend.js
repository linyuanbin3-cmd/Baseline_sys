(function () {
  const state = {
    pageData: window.BASELINE_TREND_DATA || {},
    charts: new Map(),
    editingChart: null,
  };

  const els = {
    start: document.getElementById("trendStartDate"),
    end: document.getElementById("trendEndDate"),
    recipe: document.getElementById("trendRecipe"),
    metric: document.getElementById("trendMetric"),
    status: document.getElementById("trendStatus"),
    remarkOnly: document.getElementById("trendRemarkOnly"),
    reset: document.getElementById("trendReset"),
    chartGrid: document.getElementById("baselineTrendCharts"),
    tableBody: document.getElementById("trendTableBody"),
    tableCount: document.getElementById("trendTableCount"),
    deleteSelected: document.getElementById("trendDeleteSelected"),
    exportLink: document.getElementById("trendExportLink"),
    modal: document.getElementById("trendChartModal"),
    form: document.getElementById("trendChartForm"),
  };

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  }

  function formatValue(value, chartData) {
    const numeric = Number(value);
    if (!Number.isFinite(numeric)) return value ?? "";
    if (chartData?.format === "integer") return String(Math.round(numeric));
    if (chartData?.format === "percent") return `${(numeric * 100).toFixed(Number(chartData.decimals ?? 2))}%`;
    if (chartData?.format === "percentage") return `${numeric.toFixed(Number(chartData.decimals ?? 2))}%`;
    return numeric.toFixed(Number(chartData?.decimals ?? 2));
  }

  function columnFormat(column) {
    const type = String(column?.type || "");
    if (type === "percent") return { format: "percent", decimals: 2 };
    if (type === "percentage") return { format: "percentage", decimals: 2 };
    if (type === "float-0") return { format: "decimal", decimals: 1 };
    if (type === "float-00") return { format: "decimal", decimals: 2 };
    if (type === "float-000") return { format: "decimal", decimals: 3 };
    if (type === "number" || type === "calculated") return { format: "decimal", decimals: 2 };
    return null;
  }

  function formatTableValue(value, column) {
    const config = columnFormat(column);
    if (!config) return value ?? "";
    return formatValue(value, config);
  }

  function compactMarkLineName(name) {
    const value = String(name || "").toLowerCase();
    if (value.includes("upper")) return "U";
    if (value.includes("target")) return "T";
    if (value.includes("lower")) return "L";
    return String(name || "");
  }

  function selectedCharts() {
    const charts = state.pageData.charts || [];
    const requested = String(els.metric?.value || state.pageData.default_metric || "");
    const selected = charts.filter((chart) => String(chart.metric || chart.y_field || chart.id) === requested || String(chart.y_field) === requested);
    return selected.length ? selected : charts;
  }

  function buildSeriesData(chartData) {
    const values = chartData?.values || [];
    const remarks = chartData?.remarks || [];
    const judgmentStatuses = chartData?.judgment_statuses || [];
    const judgmentMessages = chartData?.judgment_messages || [];
    const recipes = chartData?.recipes || [];
    const max = chartData?.warning_max ?? chartData?.upper;
    const min = chartData?.warning_min ?? chartData?.lower;
    return values.map((value, index) => {
      const numeric = Number(value);
      const remark = String(remarks[index] || "").trim();
      const judgmentStatus = String(judgmentStatuses[index] || "normal");
      const ruleAbnormal = judgmentStatus === "abnormal";
      const ruleWarning = judgmentStatus === "warning";
      const unconfigured = judgmentStatus === "unconfigured";
      const specAbnormal = chartData?.show_abnormal_points !== false && Number.isFinite(numeric) && (
        (Number.isFinite(Number(max)) && numeric > Number(max)) ||
        (Number.isFinite(Number(min)) && numeric < Number(min))
      );
      const abnormal = ruleAbnormal || specAbnormal;
      const warning = !abnormal && ruleWarning;
      const color = abnormal ? "#dc2626" : warning ? "#f59e0b" : unconfigured ? "#94a3b8" : "#4674f6";
      return {
        value,
        remark,
        recipe: recipes[index] || "",
        judgmentStatus,
        judgmentMessages: Array.isArray(judgmentMessages[index]) ? judgmentMessages[index] : [],
        symbol: remark ? "circle" : "emptyCircle",
        symbolSize: abnormal || warning ? 9 : remark ? 9 : 7,
        itemStyle: { color, borderColor: remark ? "#111827" : color, borderWidth: remark ? 2 : 1 },
      };
    });
  }

  function markLines(chartData) {
    if (chartData?.show_spec_lines === false) return [];
    const configured = Array.isArray(chartData?.mark_lines) ? chartData.mark_lines : [];
    if (configured.length) {
      return configured.map((line) => ({
        name: line.name,
        yAxis: line.value,
        lineStyle: { color: line.color || "#94a3b8", type: "dashed", width: 1 },
        label: { color: line.color || "#64748b" },
      }));
    }
    const lines = [];
    if (Number.isFinite(Number(chartData?.upper))) lines.push({ name: "Upper", yAxis: chartData.upper, lineStyle: { color: "#dc2626", type: "dashed", width: 1 }, label: { color: "#dc2626" } });
    if (Number.isFinite(Number(chartData?.target))) lines.push({ name: "Target", yAxis: chartData.target, lineStyle: { color: "#4674f6", type: "dashed", width: 1 }, label: { color: "#4674f6" } });
    if (Number.isFinite(Number(chartData?.lower))) lines.push({ name: "Lower", yAxis: chartData.lower, lineStyle: { color: "#16813a", type: "dashed", width: 1 }, label: { color: "#16813a" } });
    return lines;
  }

  function chartOption(chartData) {
    return {
      color: ["#4674f6"],
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "line" },
        formatter(params) {
          const item = params && params[0];
          if (!item) return "";
          const data = item.data || {};
          const groupLabel = state.pageData.group_label || "分组指标";
          const groupText = data.recipe ? `<br>${escapeHtml(groupLabel)}：${escapeHtml(data.recipe)}` : "";
          const remark = data.remark ? `<br>备注：${escapeHtml(data.remark)}` : "";
          const statusLabels = { normal: "正常", warning: "预警", abnormal: "异常", unconfigured: "未配置" };
          const judgmentStatus = data.judgmentStatus || "normal";
          const judgment = `<br>判定：${escapeHtml(statusLabels[judgmentStatus] || judgmentStatus)}`;
          const messages = Array.isArray(data.judgmentMessages) && data.judgmentMessages.length
            ? `<br>判定说明：${escapeHtml(data.judgmentMessages.join("；"))}`
            : "";
          return `${escapeHtml(item.axisValue)}${groupText}<br>${escapeHtml(item.seriesName)}：${escapeHtml(formatValue(data.value, chartData))}${remark}${judgment}${messages}`;
        },
      },
      legend: { top: 8, data: [chartData.series_name || chartData.title || "Trend"], textStyle: { color: "#4b5563", fontSize: 12 } },
      grid: { left: 54, right: 96, top: 50, bottom: 76, containLabel: true },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: chartData.dates || [],
        axisLine: { lineStyle: { color: "#d8dee8" } },
        axisTick: { alignWithLabel: true },
        axisLabel: {
          color: "#6b7280",
          fontSize: 11,
          rotate: 45,
          margin: 20,
          align: "right",
          verticalAlign: "middle",
        },
      },
      yAxis: {
        type: "value",
        min: Number.isFinite(Number(chartData.y_min)) ? Number(chartData.y_min) : undefined,
        max: Number.isFinite(Number(chartData.y_max)) ? Number(chartData.y_max) : undefined,
        interval: Number.isFinite(Number(chartData.y_step)) ? Number(chartData.y_step) : undefined,
        splitLine: { lineStyle: { color: "#edf0f5" } },
        axisLabel: { color: "#6b7280", fontSize: 11, formatter: (value) => formatValue(value, chartData) },
      },
      series: [{
        name: chartData.series_name || chartData.title || "Trend",
        type: "line",
        smooth: false,
        showSymbol: true,
        connectNulls: false,
        lineStyle: { width: 2 },
        data: buildSeriesData(chartData),
        markLine: markLines(chartData).length ? {
          symbol: "none",
          silent: true,
          label: {
            fontSize: 10,
            position: "insideEndTop",
            distance: 4,
            formatter: (params) => `${compactMarkLineName(params.name)} ${formatValue(params.value, chartData)}`,
          },
          data: markLines(chartData),
        } : undefined,
      }],
    };
  }

  function disposeCharts() {
    state.charts.forEach((chart) => chart.dispose());
    state.charts.clear();
  }

  function renderCharts() {
    if (!els.chartGrid || !window.echarts) return;
    disposeCharts();
    const charts = selectedCharts();
    if (!charts.length) {
      els.chartGrid.innerHTML = '<div class="trend-empty">暂无可用趋势图</div>';
      return;
    }
    els.chartGrid.innerHTML = charts.map((chart, index) => `
      <article class="trend-chart-card">
        <div class="trend-chart-card__head">
          <div class="trend-chart-card__title">
            <h3>${escapeHtml(chart.title || "趋势图")}</h3>
            <button class="trend-chart-edit" type="button" data-chart-index="${index}" title="图表设置" aria-label="图表设置">✎</button>
          </div>
        </div>
        <div class="trend-chart-card__plot" data-chart-index="${index}"></div>
      </article>
    `).join("");
    charts.forEach((chartData, index) => {
      const node = els.chartGrid.querySelector(`.trend-chart-card__plot[data-chart-index="${index}"]`);
      if (!node) return;
      const chart = window.echarts.init(node);
      chart.setOption(chartOption(chartData), true);
      state.charts.set(String(index), chart);
    });
  }

  function filteredRows() {
    let rows = [...(state.pageData.rows || [])];
    const status = els.status?.value || "";
    if (status) rows = rows.filter((row) => String(row.judgment_status || row.status || "") === status);
    if (els.remarkOnly?.checked) rows = rows.filter((row) => String(row.remark || "").trim());
    return rows;
  }

  function renderTableLegacy() {
    const columns = state.pageData.table_columns || [];
    const rows = filteredRows();
    if (els.tableCount) els.tableCount.textContent = `${rows.length} 条`;
    if (!els.tableBody) return;
    els.tableBody.innerHTML = rows.length
      ? rows.map((row) => `<tr>${columns.map((col) => {
        const value = row[col.key] ?? "";
        const displayValue = formatTableValue(value, col);
        if (col.key === "status" && value) {
          const ok = String(value) === "正常";
          return `<td><span class="trend-status ${ok ? "is-ok" : ""}">${escapeHtml(displayValue)}</span></td>`;
        }
        return `<td title="${escapeHtml(value)}">${escapeHtml(displayValue)}</td>`;
      }).join("")}</tr>`).join("")
      : `<tr><td colspan="${Math.max(columns.length, 1)}">暂无记录</td></tr>`;
  }

  function renderTable() {
    const columns = state.pageData.table_columns || [];
    const rows = filteredRows();
    if (els.tableCount) els.tableCount.textContent = `${rows.length} 条`;
    if (!els.tableBody) return;
    els.tableBody.innerHTML = rows.length
      ? rows.map((row) => `<tr data-record-id="${escapeHtml(row.id ?? "")}">
        <td class="trend-table-check-cell"><input type="checkbox" data-trend-select-row value="${escapeHtml(row.id ?? "")}" aria-label="选择记录"></td>
        ${columns.map((col) => {
        const value = row[col.key] ?? "";
        const displayValue = formatTableValue(value, col);
        if (col.key === "status" && value) {
          const ok = String(value) === "正常";
          return `<td><span class="trend-status ${ok ? "is-ok" : ""}">${escapeHtml(displayValue)}</span></td>`;
        }
        return `<td title="${escapeHtml(value)}">${escapeHtml(displayValue)}</td>`;
      }).join("")}
        <td class="trend-table-action-cell"><button class="trend-text-button trend-text-button--danger" type="button" data-delete-record="${escapeHtml(row.id ?? "")}">删除</button></td>
      </tr>`).join("")
      : `<tr><td colspan="${Math.max(columns.length + 2, 1)}">暂无记录</td></tr>`;
    updateDeleteState();
  }

  function selectedRecordIds() {
    return Array.from(document.querySelectorAll("[data-trend-select-row]:checked"))
      .map((input) => input.value)
      .filter(Boolean);
  }

  function updateDeleteState() {
    const selected = selectedRecordIds();
    if (els.deleteSelected) {
      els.deleteSelected.disabled = selected.length === 0;
      els.deleteSelected.textContent = selected.length ? `删除选中(${selected.length})` : "删除选中";
    }
    const selectAll = document.querySelector("[data-trend-select-all]");
    const rowChecks = Array.from(document.querySelectorAll("[data-trend-select-row]"));
    if (selectAll) {
      selectAll.checked = rowChecks.length > 0 && rowChecks.every((input) => input.checked);
      selectAll.indeterminate = rowChecks.some((input) => input.checked) && !selectAll.checked;
    }
  }

  async function deleteRecords(ids) {
    const recordIds = ids.filter(Boolean);
    if (!recordIds.length) return;
    if (!window.confirm(`确认删除 ${recordIds.length} 条记录？`)) return;
    const res = await fetch(state.pageData.api_data_url.replace("/data", "/records"), {
      method: "DELETE",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids: recordIds }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      alert(data.error || "删除记录失败");
      return;
    }
    await refreshData();
  }

  function dateRange() {
    const start = els.start?.value || "";
    const end = els.end?.value || "";
    return start || end ? `${start} ~ ${end}` : "";
  }

  function updateExportLink() {
    if (!els.exportLink || !state.pageData.export_url) return;
    const params = new URLSearchParams();
    if (dateRange()) params.set("date_range", dateRange());
    if (els.recipe?.value) {
      params.set("group", els.recipe.value);
      params.set("recipe", els.recipe.value);
    }
    els.exportLink.href = params.toString() ? `${state.pageData.export_url}?${params.toString()}` : state.pageData.export_url;
  }

  async function refreshData() {
    const params = new URLSearchParams();
    if (dateRange()) params.set("date_range", dateRange());
    if (els.recipe?.value) params.set("group", els.recipe.value);
    if (els.metric?.value) params.set("metric", els.metric.value);
    const res = await fetch(`${state.pageData.api_data_url}?${params.toString()}`);
    const data = await res.json();
    state.pageData = { ...state.pageData, ...data };
    updateExportLink();
    renderCharts();
    renderTable();
  }

  function formatCode(chart) {
    const decimals = Number(chart?.decimals ?? 2);
    if (chart?.format === "integer" || decimals === 0) return "float-0";
    if (decimals === 3) return "float-000";
    return "float-00";
  }

  function openChartModal(chart) {
    if (!els.modal || !els.form || !chart) return;
    state.editingChart = chart;
    els.form.chart_id.value = chart.base_id || chart.id || chart.y_field || "";
    els.form.metric.value = chart.metric || chart.y_field || "";
    els.form.group_field.value = chart.group_field || state.pageData.group_field || "";
    els.form.group_value.value = chart.group_value || "";
    els.form.y_min.value = chart.y_min ?? "";
    els.form.y_max.value = chart.y_max ?? "";
    els.form.y_step.value = chart.y_step ?? "";
    els.form.format.value = formatCode(chart);
    els.form.warning_min.value = chart.warning_min ?? chart.lower ?? "";
    els.form.warning_max.value = chart.warning_max ?? chart.upper ?? "";
    els.modal.hidden = false;
  }

  function closeChartModal() {
    if (els.modal) els.modal.hidden = true;
    state.editingChart = null;
  }

  function valueOrNull(value) {
    return String(value ?? "").trim() === "" ? "" : value;
  }

  async function saveChartSettings(event) {
    event.preventDefault();
    if (!state.editingChart || !els.form) return;
    const existing = await fetch(`${state.pageData.api_data_url.replace('/data', '/config/charts')}`).then((res) => res.json());
    const config = existing.config || { layout: "2", charts: [] };
    const form = els.form;
    const chartId = form.chart_id.value || state.editingChart.base_id || state.editingChart.id;
    const nextChart = {
      id: chartId,
      title: state.editingChart.title || "Trend",
      x_field: state.editingChart.x_field || state.pageData.trend_display?.x_axis_field || "date",
      y_field: form.metric.value || state.editingChart.y_field,
      filter_field: form.group_field.value || "",
      filter_value: form.group_value.value || "",
      y_min: valueOrNull(form.y_min.value),
      y_max: valueOrNull(form.y_max.value),
      y_step: valueOrNull(form.y_step.value),
      format: form.format.value || "float-00",
      warning_min: valueOrNull(form.warning_min.value),
      warning_target: state.editingChart.warning_target ?? state.editingChart.target ?? "",
      warning_max: valueOrNull(form.warning_max.value),
      enabled: true,
      order: Number(state.editingChart.order || 999),
    };
    const key = (item) => [item.y_field, item.filter_field || "", String(item.filter_value || "")].join("::");
    const nextKey = key(nextChart);
    const charts = (config.charts || []).filter((item) => key(item) !== nextKey && item.id !== chartId);
    charts.push(nextChart);
    const saveRes = await fetch(state.pageData.api_data_url.replace('/data', '/config/charts'), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ layout: config.layout || "2", charts }),
    });
    const saved = await saveRes.json();
    if (!saveRes.ok || saved.ok === false) {
      alert(saved.error || "保存图表设置失败");
      return;
    }
    closeChartModal();
    await refreshData();
  }

  function bind() {
    [els.start, els.end, els.recipe, els.metric].forEach((el) => el?.addEventListener("change", refreshData));
    [els.status, els.remarkOnly].forEach((el) => el?.addEventListener("change", () => {
      renderTable();
    }));
    els.tableBody?.addEventListener("change", (event) => {
      if (event.target.matches("[data-trend-select-row]")) updateDeleteState();
    });
    els.tableBody?.addEventListener("click", (event) => {
      const button = event.target.closest("[data-delete-record]");
      if (!button) return;
      deleteRecords([button.dataset.deleteRecord]);
    });
    document.querySelector("[data-trend-select-all]")?.addEventListener("change", (event) => {
      document.querySelectorAll("[data-trend-select-row]").forEach((input) => {
        input.checked = event.target.checked;
      });
      updateDeleteState();
    });
    els.deleteSelected?.addEventListener("click", () => deleteRecords(selectedRecordIds()));
    els.reset?.addEventListener("click", () => {
      [els.start, els.end, els.recipe, els.status].forEach((el) => { if (el) el.value = ""; });
      if (els.metric) els.metric.value = state.pageData.default_metric || els.metric.options[0]?.value || "";
      if (els.remarkOnly) els.remarkOnly.checked = false;
      refreshData();
    });
    els.chartGrid?.addEventListener("click", (event) => {
      const button = event.target.closest(".trend-chart-edit");
      if (!button) return;
      const chart = selectedCharts()[Number(button.dataset.chartIndex)];
      openChartModal(chart);
    });
    els.form?.addEventListener("submit", saveChartSettings);
    document.querySelectorAll("[data-close-chart-modal]").forEach((el) => el.addEventListener("click", closeChartModal));
    window.addEventListener("resize", () => state.charts.forEach((chart) => chart.resize()));
  }

  bind();
  updateExportLink();
  renderCharts();
  renderTable();
})();
