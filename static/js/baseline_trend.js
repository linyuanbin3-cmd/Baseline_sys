(function () {
  const state = {
    pageData: window.BASELINE_TREND_DATA || {},
    chart: null,
  };

  const els = {
    start: document.getElementById("trendStartDate"),
    end: document.getElementById("trendEndDate"),
    recipe: document.getElementById("trendRecipe"),
    metric: document.getElementById("trendMetric"),
    status: document.getElementById("trendStatus"),
    remarkOnly: document.getElementById("trendRemarkOnly"),
    reset: document.getElementById("trendReset"),
    chart: document.getElementById("baselineTrendChart"),
    chartTitle: document.getElementById("trendChartTitle"),
    tableBody: document.getElementById("trendTableBody"),
    tableCount: document.getElementById("trendTableCount"),
    exportLink: document.getElementById("trendExportLink"),
  };

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  }

  function formatValue(value, chartData) {
    const numeric = Number(value);
    if (!Number.isFinite(numeric)) return value ?? "";
    if (chartData?.format === "integer") return String(Math.round(numeric));
    if (chartData?.format === "percentage") return `${numeric.toFixed(Number(chartData.decimals ?? 2))}%`;
    return numeric.toFixed(Number(chartData?.decimals ?? 2));
  }

  function selectedChart() {
    const charts = state.pageData.charts || [];
    const requested = String(els.metric?.value || state.pageData.default_metric || "");
    const configured = charts.find((chart) => String(chart.id) === requested || String(chart.y_field) === requested) || charts[0];
    const fromConfigured = hydrateChartFromRows(configured);
    if (fromConfigured && fromConfigured.values.length) return fromConfigured;

    const numericColumns = (state.pageData.table_columns || []).filter((col) => ["number", "percentage", "calculated"].includes(col.type));
    const requestedColumn = numericColumns.find((col) => String(col.key) === String(els.metric?.value));
    const requestedChart = requestedColumn ? chartFromColumn(requestedColumn) : null;
    if (requestedChart && requestedChart.values.length) return requestedChart;

    for (const col of numericColumns) {
      const fallback = chartFromColumn(col);
      if (fallback.values.length) {
        return fallback;
      }
    }
    return fromConfigured || configured;
  }

  function hydrateChartFromRows(chartData) {
    if (!chartData) return null;
    if (Array.isArray(chartData.values) && chartData.values.length) return chartData;
    const key = chartData.y_field;
    if (!key) return chartData;
    const rows = state.pageData.rows || [];
    const pairs = rows
      .map((row) => ({
        date: String(row[chartData.x_field || state.pageData.trend_display?.x_axis_field || "date"] || ""),
        value: row[key],
        remark: String(row.remark || ""),
        judgmentStatus: String(row.judgment_status || "normal"),
        judgmentMessages: Array.isArray(row.judgment_messages) ? row.judgment_messages : [],
        recipe: String(row.recipe || row.target || row.model || row.equipment || ""),
      }))
      .filter((item) => item.value !== "" && item.value !== null && item.value !== undefined);
    return {
      ...chartData,
      dates: pairs.map((item) => item.date),
      values: pairs.map((item) => Number(String(item.value).replace("%", ""))),
      remarks: pairs.map((item) => item.remark),
      judgment_statuses: pairs.map((item) => item.judgmentStatus),
      judgment_messages: pairs.map((item) => item.judgmentMessages),
      recipes: pairs.map((item) => item.recipe),
    };
  }

  function chartFromColumn(column) {
    const rows = state.pageData.rows || [];
    const pairs = rows
      .map((row) => ({
        date: String(row[state.pageData.trend_display?.x_axis_field || "date"] || ""),
        value: row[column.key],
        remark: String(row.remark || ""),
        judgmentStatus: String(row.judgment_status || "normal"),
        judgmentMessages: Array.isArray(row.judgment_messages) ? row.judgment_messages : [],
        recipe: String(row.recipe || row.target || row.model || row.equipment || ""),
      }))
      .filter((item) => item.value !== "" && item.value !== null && item.value !== undefined);
    return {
      id: column.key,
      title: `${column.label || column.key} Trend`,
      series_name: column.label || column.key,
      dates: pairs.map((item) => item.date),
      values: pairs.map((item) => Number(String(item.value).replace("%", ""))),
      remarks: pairs.map((item) => item.remark),
      judgment_statuses: pairs.map((item) => item.judgmentStatus),
      judgment_messages: pairs.map((item) => item.judgmentMessages),
      recipes: pairs.map((item) => item.recipe),
      format: column.type === "percentage" ? "percentage" : "decimal",
      decimals: 2,
      y_field: column.key,
      x_field: "date",
      mark_lines: [],
    };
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
        itemStyle: {
          color,
          borderColor: remark ? "#111827" : color,
          borderWidth: remark ? 2 : 1,
        },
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

  function renderChart() {
    if (!els.chart || !window.echarts) return;
    const chartData = selectedChart();
    if (!chartData) {
      els.chart.innerHTML = '<div class="trend-empty">暂无可用趋势图</div>';
      return;
    }
    els.chartTitle.textContent = chartData.title || "趋势图";
    if (!state.chart) state.chart = window.echarts.init(els.chart);
    state.chart.setOption({
      color: ["#4674f6"],
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "line" },
        formatter(params) {
          const item = params && params[0];
          if (!item) return "";
          const data = item.data || {};
          const recipe = data.recipe ? `<br>Recipe：${escapeHtml(data.recipe)}` : "";
          const remark = data.remark ? `<br>备注：${escapeHtml(data.remark)}` : "";
          const statusLabels = { normal: "正常", warning: "预警", abnormal: "异常", unconfigured: "未配置" };
          const judgmentStatus = data.judgmentStatus || "normal";
          const judgment = `<br>判定：${escapeHtml(statusLabels[judgmentStatus] || judgmentStatus)}`;
          const messages = Array.isArray(data.judgmentMessages) && data.judgmentMessages.length
            ? `<br>判定说明：${escapeHtml(data.judgmentMessages.join("；"))}`
            : "";
          return `${escapeHtml(item.axisValue)}${recipe}<br>${escapeHtml(item.seriesName)}：${escapeHtml(formatValue(data.value, chartData))}${remark}${judgment}${messages}`;
        },
      },
      legend: { top: 8, data: [chartData.series_name || chartData.title || "Trend"], textStyle: { color: "#4b5563", fontSize: 12 } },
      grid: { left: 54, right: 26, top: 52, bottom: 42, containLabel: true },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: chartData.dates || [],
        axisLine: { lineStyle: { color: "#d8dee8" } },
        axisTick: { alignWithLabel: true },
        axisLabel: { color: "#6b7280", fontSize: 11 },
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
          label: { fontSize: 11, formatter: (params) => `${params.name}: ${formatValue(params.value, chartData)}` },
          data: markLines(chartData),
        } : undefined,
      }],
    }, true);
  }

  function filteredRows() {
    let rows = [...(state.pageData.rows || [])];
    const status = els.status?.value || "";
    if (status) rows = rows.filter((row) => String(row.status || "") === status);
    if (els.remarkOnly?.checked) rows = rows.filter((row) => String(row.remark || "").trim());
    return rows;
  }

  function renderTable() {
    const columns = state.pageData.table_columns || [];
    const rows = filteredRows();
    els.tableCount.textContent = `${rows.length} 条`;
    els.tableBody.innerHTML = rows.length
      ? rows.map((row) => `<tr>${columns.map((col) => {
        const value = row[col.key] ?? "";
        if (col.key === "status" && value) {
          const ok = String(value) === "正常";
          return `<td><span class="trend-status ${ok ? "is-ok" : ""}">${escapeHtml(value)}</span></td>`;
        }
        return `<td title="${escapeHtml(value)}">${escapeHtml(value)}</td>`;
      }).join("")}</tr>`).join("")
      : `<tr><td colspan="${Math.max(columns.length, 1)}">暂无记录</td></tr>`;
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
    if (els.recipe?.value) params.set("recipe", els.recipe.value);
    els.exportLink.href = params.toString() ? `${state.pageData.export_url}?${params.toString()}` : state.pageData.export_url;
  }

  async function refreshData() {
    const params = new URLSearchParams();
    if (dateRange()) params.set("date_range", dateRange());
    if (els.recipe?.value) params.set("recipe", els.recipe.value);
    const res = await fetch(`${state.pageData.api_data_url}?${params.toString()}`);
    const data = await res.json();
    state.pageData = { ...state.pageData, ...data };
    updateExportLink();
    renderChart();
    renderTable();
  }

  function bind() {
    [els.start, els.end, els.recipe].forEach((el) => el?.addEventListener("change", refreshData));
    [els.metric, els.status, els.remarkOnly].forEach((el) => el?.addEventListener("change", () => {
      renderChart();
      renderTable();
    }));
    els.reset?.addEventListener("click", () => {
      [els.start, els.end, els.recipe, els.status].forEach((el) => { if (el) el.value = ""; });
      if (els.metric && els.metric.options.length) els.metric.selectedIndex = 0;
      if (els.remarkOnly) els.remarkOnly.checked = false;
      refreshData();
    });
    window.addEventListener("resize", () => state.chart?.resize());
  }

  bind();
  updateExportLink();
  renderChart();
  renderTable();
})();
