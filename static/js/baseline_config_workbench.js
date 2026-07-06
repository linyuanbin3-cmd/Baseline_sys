(function () {
  const dataNode = document.getElementById("baselineConfigData");
  let config = dataNode ? JSON.parse(dataNode.textContent || "{}") : {};

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  function setStatus(selector, message, ok = true) {
    const node = typeof selector === "string" ? $(selector) : selector;
    if (!node) return;
    node.textContent = message;
    node.classList.toggle("is-error", !ok);
    node.classList.toggle("is-success", ok);
  }

  async function requestJson(url, options) {
    if (!url) throw new Error("保存地址不存在");
    const response = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || body.ok === false) {
      throw new Error(body.error || body.message || `请求失败 ${response.status}`);
    }
    return body;
  }

  function boolValue(node) {
    if (!node) return false;
    if (node.type === "checkbox") return node.checked;
    return node.value === "true";
  }

  function requiredBoolValue(selector, root) {
    const node = $(selector, root);
    if (!node) throw new Error(`缺少开关控件：${selector}`);
    return boolValue(node);
  }

  function initSearch() {
    const input = $("#bcWorkbenchSearch");
    if (!input) return;
    input.addEventListener("input", () => {
      const keyword = input.value.trim().toLowerCase();
      $$("[data-workbench-machine], [data-workbench-project]").forEach((node) => {
        const haystack = node.dataset.searchText || "";
        node.hidden = keyword && !haystack.includes(keyword);
      });
      initProjectPager();
    });
  }

  function refreshConfig(nextDocument = document) {
    const nextDataNode = nextDocument.getElementById("baselineConfigData");
    if (!nextDataNode) return;
    const currentDataNode = document.getElementById("baselineConfigData");
    if (currentDataNode && currentDataNode !== nextDataNode) {
      currentDataNode.textContent = nextDataNode.textContent || "{}";
    }
    config = JSON.parse(nextDataNode.textContent || "{}");
  }

  function initTabs() {
    const tabs = $$("[data-config-tab]");
    const panels = $$("[data-tab-panel]");
    if (!tabs.length || !panels.length) return;

    const activateTab = (key, syncUrl = true) => {
      tabs.forEach((tab) => {
        tab.classList.toggle("is-active", tab.dataset.configTab === key);
      });
      panels.forEach((panel) => {
        panel.classList.toggle("is-active", panel.dataset.tabPanel === key);
      });
      if (syncUrl) {
        const url = new URL(window.location.href);
        url.searchParams.set("tab", key);
        window.history.replaceState({}, "", url);
      }
    };

    tabs.forEach((tab) => {
      tab.addEventListener("click", (event) => {
        event.preventDefault();
        activateTab(tab.dataset.configTab);
      });
    });

    const initialTab =
      new URL(window.location.href).searchParams.get("tab") ||
      tabs.find((tab) => tab.classList.contains("is-active"))?.dataset.configTab ||
      tabs[0].dataset.configTab;
    activateTab(initialTab, false);
  }

  function initProjectPager() {
    const panel = $(".bc-machine-projects");
    const pager = $("[data-project-pagination]", panel);
    if (!panel || !pager) return;
    const rows = $$("[data-workbench-project]", panel);
    const pageSize = 6;
    const visibleRows = rows.filter((row) => !row.hidden);
    const pageCount = Math.max(1, Math.ceil(visibleRows.length / pageSize));
    const selectedIndex = Math.max(0, visibleRows.findIndex((row) => row.classList.contains("is-selected")));
    let page = Number(panel.dataset.projectPage || 1);
    if (!panel.dataset.projectPage && selectedIndex >= 0) page = Math.floor(selectedIndex / pageSize) + 1;
    page = Math.min(Math.max(page, 1), pageCount);
    panel.dataset.projectPage = String(page);

    visibleRows.forEach((row, index) => {
      row.classList.toggle("is-page-hidden", index < (page - 1) * pageSize || index >= page * pageSize);
    });
    rows.filter((row) => row.hidden).forEach((row) => row.classList.remove("is-page-hidden"));

    pager.hidden = visibleRows.length <= pageSize;
    const status = $("[data-project-page-status]", pager);
    const prev = $("[data-project-page-prev]", pager);
    const next = $("[data-project-page-next]", pager);
    if (status) status.textContent = `${page} / ${pageCount}`;
    if (prev) prev.disabled = page <= 1;
    if (next) next.disabled = page >= pageCount;
  }

  function initProjectPagination() {
    const panel = $(".bc-machine-projects");
    if (!panel || panel.dataset.projectPagerReady) {
      initProjectPager();
      return;
    }
    panel.dataset.projectPagerReady = "true";
    panel.addEventListener("click", (event) => {
      const prev = event.target.closest("[data-project-page-prev]");
      const next = event.target.closest("[data-project-page-next]");
      if (!prev && !next) return;
      const current = Number(panel.dataset.projectPage || 1);
      panel.dataset.projectPage = String(current + (next ? 1 : -1));
      initProjectPager();
    });
    initProjectPager();
  }

  function initWorkbenchNavigation() {
    const page = $(".bc-workbench-page");
    if (!page || page.dataset.ajaxNavigationReady) return;
    page.dataset.ajaxNavigationReady = "true";

    async function loadWorkspace(url, pushState = true) {
      const targetUrl = new URL(url, window.location.href);
      const currentUrl = new URL(window.location.href);
      if (targetUrl.pathname !== currentUrl.pathname) {
        window.location.href = targetUrl.href;
        return;
      }

      page.classList.add("is-loading");
      try {
        const response = await fetch(targetUrl.href, {
          headers: { "X-Requested-With": "fetch" },
        });
        if (!response.ok) throw new Error(`加载失败 ${response.status}`);
        const html = await response.text();
        const nextDocument = new DOMParser().parseFromString(html, "text/html");
        const nextMain = $(".bc-workbench-main", nextDocument);
        const currentMain = $(".bc-workbench-main");
        const nextMachineList = $(".bc-workbench-machine-list", nextDocument);
        const currentMachineList = $(".bc-workbench-machine-list");
        if (!nextMain || !currentMain) throw new Error("响应内容缺少工作区");

        currentMain.replaceWith(nextMain);
        if (nextMachineList && currentMachineList) currentMachineList.replaceWith(nextMachineList);
        refreshConfig(nextDocument);
        initDynamicWorkbench();
        if (pushState) window.history.pushState({ baselineConfigUrl: targetUrl.href }, "", targetUrl.href);
      } catch (error) {
        window.location.href = targetUrl.href;
      } finally {
        page.classList.remove("is-loading");
      }
    }

    page.addEventListener("click", (event) => {
      const link = event.target.closest(".bc-workbench-machine[href], .bc-workbench-project-table a[href]");
      if (!link || event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      loadWorkspace(link.href);
    });

    window.addEventListener("popstate", () => {
      loadWorkspace(window.location.href, false);
    });
  }

  function collectColumns() {
    sortFieldRows();
    return $$("#bcFieldRows [data-field-row]").map((row, index) => {
      const order = Number($('[name="sort_order"]', row)?.value || row.dataset.sortOrder || index + 1);
      return {
        key: $('[name="key"]', row).value.trim(),
        label: $('[name="label"]', row).value.trim(),
        type: $('[name="type"]', row).value,
        unit: $('[name="unit"]', row).value.trim(),
        required: boolValue($('[name="required"]', row)),
        source: $('[name="source"]', row).value,
        importable: boolValue($('[name="importable"]', row)),
        order,
        sort_order: order,
      };
    }).filter((item) => item.key);
  }

  function sortFieldRows() {
    const tbody = $("#bcFieldRows");
    if (!tbody) return;
    const rows = Array.from(tbody.querySelectorAll("[data-field-row]"));
    rows
      .map((row, index) => {
        const value = Number($('[name="sort_order"]', row)?.value || row.dataset.sortOrder || index + 1);
        return { row, index, order: Number.isFinite(value) && value > 0 ? value : Number.MAX_SAFE_INTEGER };
      })
      .sort((left, right) => left.order - right.order || left.index - right.index)
      .forEach(({ row, order }) => {
        if (order !== Number.MAX_SAFE_INTEGER) row.dataset.sortOrder = String(order);
        tbody.appendChild(row);
      });
  }

  function initFields() {
    $("#bcAddFieldButton")?.addEventListener("click", () => {
      const tbody = $("#bcFieldRows");
      if (!tbody) return;
      const row = document.createElement("tr");
      row.dataset.fieldRow = "";
      row.dataset.sortOrder = String(tbody.children.length + 1);
      row.innerHTML = `
        <td><input class="bc-sort-input" name="sort_order" type="number" min="1" step="1" value="${tbody.children.length + 1}" aria-label="排序"></td>
        <td><input name="key" value=""></td>
        <td><input name="label" value=""></td>
        <td><span class="bc-select-shell"><select name="type"><option value="text">text</option><option value="number">number</option><option value="float-0">float-0</option><option value="float-00">float-00</option><option value="float-000">float-000</option><option value="percent">percent</option><option value="date">date</option><option value="datetime">datetime</option></select></span></td>
        <td><span class="bc-select-shell"><select name="source"><option value="manual">manual</option><option value="system">system</option><option value="calculated">calculated</option></select></span></td>
        <td><input name="unit" value=""></td>
        <td><input type="checkbox" name="required"></td>
        <td><input type="checkbox" name="importable" checked></td>
        <td><button class="bc-text-action" type="button" data-delete-field>删除</button></td>`;
      tbody.appendChild(row);
    });

    $("#bcFieldRows")?.addEventListener("input", (event) => {
      if (event.target.matches('[name="sort_order"]')) sortFieldRows();
    });

    $("#bcFieldRows")?.addEventListener("click", (event) => {
      const button = event.target.closest("[data-delete-field]");
      if (button) button.closest("[data-field-row]")?.remove();
    });

    $("#bcSaveColumnsButton")?.addEventListener("click", async () => {
      try {
        await requestJson(config.saveColumnsUrl, {
          method: "POST",
          body: JSON.stringify({ columns: collectColumns() }),
        });
        setStatus("#bcColumnsSaveStatus", "已保存");
      } catch (error) {
        setStatus("#bcColumnsSaveStatus", error.message, false);
      }
    });
  }

  function initCalculations() {
    let activeCalculationRow = null;
    let formulaSuggestBox = $('.bc-formula-suggest');
    const formulaFunctions = Array.isArray(config.formulaFunctions) ? config.formulaFunctions : [];
    const formulaFunctionNames = new Set(formulaFunctions.map((item) => String(item.name || item).toUpperCase()));
    const formulaFields = (Array.isArray(config.availableFields) ? config.availableFields : []).filter((field) => {
      const type = String(field.type || '').toLowerCase();
      return ['number', 'calculated', 'percent', 'percentage', 'float-0', 'float-00', 'float-000'].includes(type);
    });

    function calculationRows() {
      return $$('[data-calculation-row]');
    }

    function activeRow() {
      return activeCalculationRow?.isConnected ? activeCalculationRow : calculationRows()[0];
    }

    function calculationRulePayload(row, index = 0) {
      return {
        id: row.dataset.ruleId || `calculation_rule_${index + 1}`,
        name: $('[name="calculation_name"]', row)?.value.trim(),
        output_field: $('[name="calculation_output"]', row)?.value.trim(),
        formula: $('[name="calculation_formula"]', row)?.value.trim(),
        status: $('[name="calculation_status"]', row)?.value || 'draft',
      };
    }

    function collectCalculationRules() {
      return calculationRows().map((row, index) => calculationRulePayload(row, index)).filter((rule) => (
        rule.name || rule.output_field || rule.formula
      ));
    }

    function formulaInputs(formula) {
      const inputs = {};
      const tokens = String(formula || '').match(/\b[A-Za-z_][A-Za-z0-9_]*\b/g) || [];
      tokens.forEach((token) => {
        if (!formulaFunctionNames.has(token.toUpperCase())) inputs[token] = 1;
      });
      return inputs;
    }

    function suggestionItems(query) {
      const normalized = String(query || '').toLowerCase();
      const functionItems = formulaFunctions.map((item) => ({
        type: 'function',
        value: String(item.name || item),
        title: String(item.name || item),
        detail: item.signature || '',
        description: item.description || '',
      }));
      const fieldItems = formulaFields.map((field) => ({
        type: 'field',
        value: String(field.key || field),
        title: String(field.label || field.key || field),
        detail: String(field.key || field),
        description: field.type ? `字段类型：${field.type}` : '',
      }));
      return [...functionItems, ...fieldItems].filter((item) => {
        if (!normalized) return true;
        return item.value.toLowerCase().includes(normalized)
          || item.title.toLowerCase().includes(normalized)
          || item.detail.toLowerCase().includes(normalized);
      }).slice(0, 12);
    }

    function escapeHtml(value) {
      return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function ensureSuggestBox() {
      if (formulaSuggestBox) return formulaSuggestBox;
      formulaSuggestBox = document.createElement('div');
      formulaSuggestBox.className = 'bc-formula-suggest';
      formulaSuggestBox.hidden = true;
      document.body.appendChild(formulaSuggestBox);
      return formulaSuggestBox;
    }

    function currentToken(textarea) {
      const beforeCaret = textarea.value.slice(0, textarea.selectionStart || 0);
      const match = beforeCaret.match(/([A-Za-z_][A-Za-z0-9_]*)$/);
      if (match) return { value: match[1], start: beforeCaret.length - match[1].length };
      if (beforeCaret.endsWith('=')) return { value: '', start: beforeCaret.length };
      return null;
    }

    function hideSuggestions() {
      if (formulaSuggestBox) formulaSuggestBox.hidden = true;
    }

    function moveSuggestion(box, step) {
      const items = $$('.bc-formula-suggest-item', box);
      if (!items.length) return;
      const current = items.findIndex((item) => item.classList.contains('is-active'));
      const next = current < 0 ? 0 : (current + step + items.length) % items.length;
      items.forEach((item, index) => item.classList.toggle('is-active', index === next));
      items[next].scrollIntoView({ block: 'nearest' });
    }

    function insertSuggestion(textarea, item) {
      const token = currentToken(textarea) || { value: '', start: textarea.selectionStart || 0 };
      const end = textarea.selectionStart || 0;
      const insert = item.type === 'function' ? `${item.value}(` : item.value;
      textarea.value = `${textarea.value.slice(0, token.start)}${insert}${textarea.value.slice(end)}`;
      const caret = token.start + insert.length;
      textarea.focus();
      textarea.setSelectionRange(caret, caret);
      hideSuggestions();
    }

    function showSuggestions(textarea) {
      const token = currentToken(textarea);
      if (!token) {
        hideSuggestions();
        return;
      }
      const items = suggestionItems(token.value);
      if (!items.length) {
        hideSuggestions();
        return;
      }
      const box = ensureSuggestBox();
      box.innerHTML = items.map((item, index) => `
        <button class="bc-formula-suggest-item ${index === 0 ? 'is-active' : ''}" type="button" data-index="${index}">
          <span class="bc-formula-suggest-kind">${item.type === 'function' ? 'fx' : '字段'}</span>
          <span class="bc-formula-suggest-main">${escapeHtml(item.title)}</span>
          <span class="bc-formula-suggest-detail">${escapeHtml(item.detail)}</span>
          ${item.description ? `<span class="bc-formula-suggest-desc">${escapeHtml(item.description)}</span>` : ''}
        </button>`).join('');
      box._items = items;
      box._textarea = textarea;
      const rect = textarea.getBoundingClientRect();
      box.style.left = `${rect.left + window.scrollX}px`;
      box.style.top = `${rect.bottom + window.scrollY + 4}px`;
      box.style.width = `${Math.min(rect.width, 520)}px`;
      box.hidden = false;
    }

    function setupFormulaEditor(row) {
      const textarea = $('[name="calculation_formula"]', row);
      if (!textarea || textarea.dataset.formulaEditorReady) return;
      textarea.dataset.formulaEditorReady = 'true';
      textarea.setAttribute('autocomplete', 'off');
      textarea.addEventListener('focus', () => {
        activeCalculationRow = row;
        showSuggestions(textarea);
      });
      textarea.addEventListener('input', () => {
        activeCalculationRow = row;
        showSuggestions(textarea);
      });
      textarea.addEventListener('keydown', (event) => {
        const box = ensureSuggestBox();
        if (box.hidden) return;
        const active = $('.bc-formula-suggest-item.is-active', box);
        if (event.key === 'ArrowDown') {
          event.preventDefault();
          moveSuggestion(box, 1);
          return;
        }
        if (event.key === 'ArrowUp') {
          event.preventDefault();
          moveSuggestion(box, -1);
          return;
        }
        if (event.key === 'Escape') {
          event.preventDefault();
          hideSuggestions();
          return;
        }
        if ((event.key === 'Enter' || event.key === 'Tab') && active) {
          event.preventDefault();
          insertSuggestion(textarea, box._items[Number(active.dataset.index)]);
        }
      });
    }

    function setupFormulaEditors() {
      calculationRows().forEach(setupFormulaEditor);
    }

    function appendCalculationRow() {
      const host = $('#bcCalculationRows');
      if (!host) return;
      const index = calculationRows().length + 1;
      const row = document.createElement('div');
      row.className = 'bc-calculation-row';
      row.dataset.calculationRow = '';
      row.dataset.ruleId = `calculation_rule_${Date.now()}`;
      row.innerHTML = `
        <div class="bc-info-grid">
          <label>规则名称<input class="bc-calc-input" name="calculation_name" value="计算 ${index}"></label>
          <label>输出字段<input class="bc-calc-input" name="calculation_output" value=""></label>
          <label>状态<span class="bc-select-shell"><select class="bc-calc-input" name="calculation_status"><option value="draft" selected>draft</option><option value="active">active</option><option value="disabled">disabled</option></select></span></label>
        </div>
        <label class="bc-form-block">公式<textarea class="bc-formula-textarea" name="calculation_formula"></textarea></label>
        <button class="bc-text-action bc-calculation-remove" type="button" data-remove-calculation>删除计算</button>`;
      host.appendChild(row);
      setupFormulaEditor(row);
      activeCalculationRow = row;
      $('[name="calculation_formula"]', row)?.focus();
    }

    $('#bcSaveCalculationsButton')?.addEventListener('click', async () => {
      try {
        setStatus('#bcCalculationTestResult', '');
        await requestJson(config.saveCalculationsUrl, { method: 'POST', body: JSON.stringify({ rules: collectCalculationRules() }) });
        setStatus('#bcCalculationSaveStatus', '已保存');
      } catch (error) {
        setStatus('#bcCalculationSaveStatus', error.message, false);
      }
    });

    $('#bcTestCalculationButton')?.addEventListener('click', async () => {
      try {
        const row = activeRow();
        if (!row) throw new Error('请先新增计算规则');
        const rule = calculationRulePayload(row, calculationRows().indexOf(row));
        const body = await requestJson(config.testCalculationsUrl, {
          method: 'POST',
          body: JSON.stringify({
            output_field: rule.output_field,
            formula: rule.formula,
            inputs: formulaInputs(rule.formula),
          }),
        });
        setStatus('#bcCalculationTestResult', `结果：${body.result ?? '-'}`);
      } catch (error) {
        setStatus('#bcCalculationTestResult', error.message, false);
      }
    });

    $('#bcAddCalculationButton')?.addEventListener('click', appendCalculationRow);
    $('#bcCalculationRows')?.addEventListener('click', (event) => {
      const button = event.target.closest('[data-remove-calculation]');
      if (!button) return;
      const rows = calculationRows();
      if (rows.length <= 1) {
        rows[0]?.querySelectorAll('input, textarea').forEach((node) => { node.value = ''; });
        return;
      }
      button.closest('[data-calculation-row]')?.remove();
    });
    $('#bcCalculationRows')?.addEventListener('focusin', (event) => {
      const row = event.target.closest('[data-calculation-row]');
      if (row) activeCalculationRow = row;
    });
    const suggestBox = ensureSuggestBox();
    if (!suggestBox.dataset.suggestMouseReady) {
      suggestBox.dataset.suggestMouseReady = 'true';
      suggestBox.addEventListener('mousedown', (event) => {
      const button = event.target.closest('[data-index]');
      if (!button || !formulaSuggestBox?._textarea) return;
      event.preventDefault();
      insertSuggestion(formulaSuggestBox._textarea, formulaSuggestBox._items[Number(button.dataset.index)]);
      });
    }
    if (!document.documentElement.dataset.formulaSuggestDismissReady) {
      document.documentElement.dataset.formulaSuggestDismissReady = 'true';
      document.addEventListener('mousedown', (event) => {
        const box = $('.bc-formula-suggest');
        if (!box || box.hidden) return;
        if (event.target.closest('.bc-formula-suggest') || event.target.closest('[name="calculation_formula"]')) return;
        box.hidden = true;
      });
    }
    setupFormulaEditors();
  }

  function initJudgment() {
    $("#bcSaveJudgmentButton")?.addEventListener("click", async () => {
      const lower = $('[name="judgment_min"]')?.value.trim();
      const upper = $('[name="judgment_max"]')?.value.trim();
      let operator = "between";
      let value = undefined;
      if (lower && !upper) {
        operator = ">=";
        value = lower;
      } else if (!lower && upper) {
        operator = "<=";
        value = upper;
      } else if (!lower && !upper) {
        setStatus("#bcJudgmentSaveStatus", "请填写下限或上限", false);
        return;
      }
      const rule = {
        id: config.judgmentRule?.id || "rule_1",
        name: $('[name="judgment_name"]')?.value.trim(),
        field: $('[name="judgment_field"]')?.value,
        operator,
        value,
        lower: operator === "between" ? lower : undefined,
        upper: operator === "between" ? upper : undefined,
        level: $('[name="judgment_level"]')?.value,
        enabled: boolValue($('[name="judgment_enabled"]')),
        message: $('[name="judgment_description"]')?.value.trim(),
      };
      try {
        await requestJson(config.saveJudgmentRulesUrl, { method: "POST", body: JSON.stringify({ rules: [rule] }) });
        setStatus("#bcJudgmentSaveStatus", "已保存");
      } catch (error) {
        setStatus("#bcJudgmentSaveStatus", error.message, false);
      }
    });
  }

  function initTrend() {
    $("#bcSaveTrendButton")?.addEventListener("click", async () => {
      const split = (value) => String(value || "").split(",").map((item) => item.trim()).filter(Boolean);
      const payload = {
        default_metric: $('[name="trend_default_metric"]')?.value,
        selectable_metrics: split($('[name="trend_selectable_metrics"]')?.value),
        x_axis_field: $('[name="trend_x_axis_field"]')?.value,
        group_field: $('[name="trend_group_field"]')?.value,
        show_spec_lines: boolValue($('[name="trend_show_spec_lines"]')),
        show_abnormal_points: boolValue($('[name="trend_show_abnormal_points"]')),
      };
      try {
        await requestJson(config.saveTrendDisplayUrl, { method: "POST", body: JSON.stringify(payload) });
        setStatus("#bcTrendSaveStatus", "已保存");
      } catch (error) {
        setStatus("#bcTrendSaveStatus", error.message, false);
      }
    });
  }

  function initCycle() {
    $("#bcSaveCycleButton")?.addEventListener("click", async () => {
      const payload = {
        enabled: boolValue($('[name="cycle_enabled"]')),
        cycle: {
          type: $('[name="cycle_type"]')?.value,
          interval: Number($('[name="cycle_interval"]')?.value || 1),
          grace_days: Number($('[name="cycle_grace_days"]')?.value || 0),
        },
      };
      try {
        await requestJson(config.saveRecordingCycleUrl, { method: "POST", body: JSON.stringify(payload) });
        setStatus("#bcCycleSaveStatus", "已保存");
      } catch (error) {
        setStatus("#bcCycleSaveStatus", error.message, false);
      }
    });
  }

  function collectProject(panel) {
    const targets = $$("[data-project-target-row]", panel).map((row) => ({
      value: $('[name="target_value"]', row).value.trim(),
      label: $('[name="target_label"]', row).value.trim(),
      enabled: boolValue($('[name="target_enabled"]', row)),
    })).filter((item) => item.value);
    return {
      label: $('[name="project_label"]', panel).value.trim(),
      enabled: boolValue($('[name="project_enabled"]', panel)),
      sort_order: Number($('[name="project_sort_order"]', panel).value || 1),
      targets,
      show_on_home: requiredBoolValue('[name="project_show_home"]', panel),
      allow_submit: requiredBoolValue('[name="project_allow_submit"]', panel),
      allow_import: requiredBoolValue('[name="project_allow_import"]', panel),
      allow_trend: requiredBoolValue('[name="project_allow_trend"]', panel),
    };
  }

  function initProjectSettings() {
    const panel = $("[data-project-panel]");
    if (!panel) return;
    const status = $("[data-project-save-status]");

    panel.addEventListener("click", async (event) => {
      const add = event.target.closest("[data-add-project-target]");
      const remove = event.target.closest("[data-remove-project-target]");
      const save = event.target.closest("[data-save-project-config]");
      const reset = event.target.closest("[data-reset-project-config]");
      const disable = event.target.closest("[data-disable-project]");

      if (add) {
        const tbody = $("[data-project-targets]", panel);
        const row = document.createElement("tr");
        row.dataset.projectTargetRow = "";
        row.innerHTML = '<td><input name="target_value" value=""></td><td><input name="target_label" value=""></td><td><select name="target_enabled"><option value="true" selected>启用</option><option value="false">停用</option></select></td><td><button class="bc-text-action" type="button" data-remove-project-target>删除</button></td>';
        tbody.appendChild(row);
      }
      if (remove) remove.closest("[data-project-target-row]")?.remove();
      if (save) {
        try {
          await requestJson(panel.dataset.saveUrl, { method: "POST", body: JSON.stringify(collectProject(panel)) });
          setStatus(status, "已保存");
        } catch (error) {
          setStatus(status, error.message, false);
        }
      }
      if (reset && confirm("确认重置为默认配置？")) {
        try {
          await requestJson(panel.dataset.saveUrl, { method: "DELETE" });
          window.location.reload();
        } catch (error) {
          setStatus(status, error.message, false);
        }
      }
      if (disable && confirm("确认停用该项目？")) {
        try {
          const payload = collectProject(panel);
          payload.enabled = false;
          await requestJson(panel.dataset.saveUrl, { method: "POST", body: JSON.stringify(payload) });
          window.location.reload();
        } catch (error) {
          setStatus(status, error.message, false);
        }
      }
    });
  }

  function initProjectArchive() {
    if (document.documentElement.dataset.projectArchiveReady) return;
    document.documentElement.dataset.projectArchiveReady = "true";
    document.addEventListener("click", async (event) => {
      const button = event.target.closest("[data-archive-project]");
      if (!button || button.disabled) return;
      if (!confirm("确认归档该监控项目？归档后运行页入口将不可用。")) return;
      try {
        button.disabled = true;
        await requestJson(button.dataset.archiveUrl, { method: "POST", body: JSON.stringify({}) });
        window.location.reload();
      } catch (error) {
        button.disabled = false;
        alert(error.message);
      }
    });
  }

  async function initAddMachine() {
    const button = $("#bcAddMachineButton");
    if (!button || button.dataset.addMachineReady) return;
    button.dataset.addMachineReady = "true";

    button.addEventListener("click", async () => {
      try {
        button.disabled = true;
        const sourceResponse = await requestJson(config.machineCopySourcesUrl, { method: "GET" });
        const machineCode = (prompt("请输入新机台编码（小写字母、数字、- 或 _）") || "").trim();
        if (!machineCode) return;
        const moduleLabel = (prompt("请输入新机台显示名称", machineCode) || machineCode).trim();
        const equipmentType = (prompt("请输入设备类型/分组", "其他设备") || "其他设备").trim();
        const payload = {
          machine_code: machineCode,
          module_label: moduleLabel,
          equipment_type: equipmentType,
        };

        const sources = Array.isArray(sourceResponse.machines) ? sourceResponse.machines : [];
        const sourceText = sources
          .map((item) => `${item.machine_code} - ${item.name || item.machine_code}`)
          .join("\n");
        if (sources.length && confirm("是否复制已有机台配置？")) {
          const sourceMachine = (prompt(`请输入复制来源机台编码：\n${sourceText}`, config.machineCode || sources[0].machine_code) || "").trim();
          if (!sourceMachine) return;
          payload.source_machine_code = sourceMachine;
          payload.copy_config = true;
        } else {
          payload.sheet_code = (prompt("请输入默认监控项目编码", "default") || "default").trim();
          payload.sheet_label = (prompt("请输入默认监控项目名称", "Default") || "Default").trim();
        }

        const result = await requestJson(config.createMachineUrl, {
          method: "POST",
          body: JSON.stringify(payload),
        });
        window.location.href = result.url || `/maintain/baseline-config?machine_code=${encodeURIComponent(machineCode)}&tab=fields`;
      } catch (error) {
        alert(error.message);
      } finally {
        button.disabled = false;
      }
    });
  }

  function initDynamicWorkbench() {
    refreshConfig();
    initTabs();
    initProjectPagination();
    initFields();
    initCalculations();
    initJudgment();
    initTrend();
    initCycle();
    initProjectSettings();
  }

  initSearch();
  initWorkbenchNavigation();
  initAddMachine();
  initDynamicWorkbench();
  initProjectArchive();
})();
