document.addEventListener('DOMContentLoaded', () => {
    const api = new AccertPlusAPI();
    const state = {rows: [], page: 0, type: 'msbr', records: [], analysis: null};
    const edits = {};
    const get = id => document.getElementById(id);
    const money = value => value === null || value === undefined ? 'Not available' : Number(value).toLocaleString('en-US', {maximumFractionDigits: 2});
    const field = (form, name) => form.elements.namedItem(name);
    const values = form => {
        const result = {};
        for (const element of form.elements) {
            if (!element.name || element.value.trim() === '') continue;
            result[element.name] = element.type === 'number' ? Number(element.value) : element.value.trim();
        }
        return result;
    };
    function openPanel(id) {
        for (const panel of document.querySelectorAll('.panel')) panel.hidden = panel.id !== id;
        for (const tab of document.querySelectorAll('[data-panel]')) tab.setAttribute('aria-pressed', String(tab.dataset.panel === id));
    }
    document.querySelectorAll('[data-panel]').forEach(button => button.addEventListener('click', () => openPanel(button.dataset.panel)));
    document.querySelectorAll('[data-open]').forEach(button => button.addEventListener('click', () => openPanel(button.dataset.open)));
    function renderSourceRows() {
        const body = get('sourceTable').querySelector('tbody'); body.replaceChildren();
        const start = state.page * 100;
        for (const row of state.rows.slice(start, start + 100)) {
            const tr = document.createElement('tr');
            for (const key of ['Account No.', 'Item', 'Row Type', 'Factory Cost', 'Materials', 'Labor', 'Total']) {
                const td = document.createElement('td'); td.textContent = ['Factory Cost', 'Materials', 'Labor', 'Total'].includes(key) ? money(row[key]) : row[key] || '—';
                if (typeof row[key] === 'number') td.className = 'numeric'; tr.appendChild(td);
            }
            body.appendChild(tr);
        }
        get('rowPage').textContent = 'Rows ' + (start + 1) + '–' + Math.min(start + 100, state.rows.length) + ' of ' + state.rows.length;
        get('previousRows').disabled = state.page === 0;
        get('nextRows').disabled = start + 100 >= state.rows.length;
    }
    get('previousRows').addEventListener('click', () => { if (state.page > 0) {state.page--;renderSourceRows();} });
    get('nextRows').addEventListener('click', () => { if ((state.page+1)*100 < state.rows.length) {state.page++;renderSourceRows();} });
    for (const [formId, resultId] of [['scenarioForm','scenarioResult'], ['statisticalForm','statisticalResult'], ['lifecycleForm','lifecycleResult']]) {
        // A response for inputs that were edited while it was in flight is discarded, not shown.
        get(formId).addEventListener('input', () => { edits[formId] = (edits[formId] || 0) + 1; get(resultId).hidden = true; });
    }
    async function run(callback) {
        get('error').hidden = true;
        get('busy').hidden = false;
        document.querySelectorAll('button[type=submit]').forEach(button => button.disabled = true);
        try { await callback(); }
        catch (error) { get('error').textContent = error.message; get('error').hidden = false; }
        finally {
            get('busy').hidden = true;
            document.querySelectorAll('button[type=submit]').forEach(button => button.disabled = false);
        }
    }
    function table(container, headers, rows) {
        const wrap = document.createElement('div'); wrap.className = 'table-wrap';
        const element = document.createElement('table');
        const head = document.createElement('thead'); const tr = document.createElement('tr');
        for (const name of headers) { const th = document.createElement('th'); th.textContent = name; tr.appendChild(th); }
        head.appendChild(tr); element.appendChild(head);
        const body = document.createElement('tbody');
        for (const row of rows) {
            const tr = document.createElement('tr');
            for (const value of row) { const td = document.createElement('td'); td.textContent = typeof value === 'number' ? money(value) : value ?? '—'; tr.appendChild(td); }
            body.appendChild(tr);
        }
        element.appendChild(body); wrap.appendChild(element); container.appendChild(wrap);
    }
    function paragraph(container, text) { const p = document.createElement('p'); p.textContent = text; container.appendChild(p); }
    function metric(container, pairs) {
        const box = document.createElement('div'); box.className = 'metrics';
        for (const [label, value] of pairs) { const card = document.createElement('div'), small = document.createElement('span'), strong = document.createElement('strong'); small.textContent = label; strong.textContent = value; card.append(small, strong); box.appendChild(card); }
        container.appendChild(box);
    }
    function saveResult(container, result, name) {
        const button = document.createElement('button'); button.type = 'button'; button.textContent = 'Download result and assumptions';
        button.addEventListener('click', () => {
            const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], {type: 'application/json'}));
            const anchor = document.createElement('a'); anchor.href = url; anchor.download = name + '.json'; anchor.click(); URL.revokeObjectURL(url);
        });
        container.appendChild(button);
    }
    function useConstructionCost(container, result, settings) {
        const button = document.createElement('button'); button.type = 'button'; button.textContent = 'Use estimate in project economics';
        button.addEventListener('click', () => {
            const form = get('lifecycleForm');
            field(form, 'construction_schedule').value = JSON.stringify([result.estimated_total]);
            field(form, 'currency').value = settings.currency || '';
            field(form, 'capital_cost_scope').value = ['total_project','direct_construction','custom'].includes(settings.cost_scope) ? settings.cost_scope : '';
            field(form, 'price_year').value = settings.target_year || '';
            field(form, 'electrical_output_mw').value = settings.target_capacity_mw || '';
            edits.lifecycleForm = (edits.lifecycleForm || 0) + 1;
            get('lifecycleResult').hidden = true;
            openPanel('lifecycle');
        });
        container.appendChild(button);
        paragraph(container, 'Using this estimate starts with one year-0 construction payment. Edit the payment schedule to match your project.');
    }
    get('inputForm').addEventListener('submit', event => {
        event.preventDefault();
        state.rows = []; state.analysis = null;
        // A scenario still in flight was computed from the previous reference.
        edits.scenarioForm = (edits.scenarioForm || 0) + 1;
        get('inputResults').hidden = true; get('scenarioResult').hidden = true;
        run(async () => {
            const type = get('sourceType').value;
            const response = await api.processCSV(get('sourceFile').files[0], type);
            state.rows = response.data; state.type = type; state.analysis = response.analysis;
            get('loadedSource').textContent = 'Loaded reference: ' + get('sourceFile').files[0].name + ' (' + type.toUpperCase() + ').';
            get('scenarioResult').hidden = true;
            const a = response.analysis;
            get('referenceTotal').textContent = money(a.totals.Total);
            get('inputRows').textContent = a.input_rows; get('costRows').textContent = a.cost_rows;
            const warnings = AccertUtils.warningText(response);
            get('sourceWarnings').textContent = a.controls?.length === 0
                ? [warnings, 'No source total row was supplied, so the detail sum is not reconciled against a source total.'].filter(Boolean).join('\n')
                : warnings || 'No source-total discrepancy detected. This is an internal data check, not external cost-model validation.';
            const bars = get('components'); bars.replaceChildren();
            let componentTotal = 0;
            // An MSBR-layout file may still report factory costs; show them rather than folding them into the remainder.
            const reportsFactory = type === 'ahtr' || (a.missing_component_counts?.['Factory Cost'] ?? a.cost_rows) < a.cost_rows;
            for (const key of reportsFactory ? ['Factory Cost', 'Materials', 'Labor'] : ['Materials', 'Labor']) {
                const amount = a.totals[key]; componentTotal += amount;
                const missing = a.missing_component_counts?.[key] || 0;
                const row = document.createElement('div'); row.className = 'bar-row';
                const label = document.createElement('span'); label.textContent = key + (missing ? ' (' + missing + ' missing)' : '');
                const track = document.createElement('div'); track.className = 'bar-track';
                const fill = document.createElement('div'); fill.className = 'bar-fill'; fill.style.width = (a.totals.Total ? Math.max(0, Math.min(100, amount / a.totals.Total * 100)) : 0) + '%'; track.appendChild(fill);
                const number = document.createElement('span'); number.className = 'bar-value'; number.textContent = missing === a.cost_rows ? 'Not available' : money(amount) + (missing ? ' known' : '');
                row.append(label, track, number); bars.appendChild(row);
            }
            get('unallocated').textContent = 'Unallocated cost / source rounding: ' + money(a.totals.Total - componentTotal) + '. Missing components are not treated as measured zeros.';
            state.page = 0; renderSourceRows();
            get('inputResults').hidden = false;
        });
    });
    get('downloadSource').addEventListener('click', () => AccertUtils.downloadCSV(state.rows, state.type));
    get('scenarioForm').addEventListener('submit', event => {
        event.preventDefault();
        get('scenarioResult').hidden = true;
        run(async () => {
            if (!state.rows.length) throw new Error('Load a reference cost file first.');
            if (!state.analysis.prediction_ready) throw new Error(state.analysis.blocking_issues.map(x => x.message).join('\n'));
            const form = event.currentTarget, settings = values(form);
            if ('estimate_class' in settings) settings.estimate_class = Number(settings.estimate_class);
            settings.component_multipliers = {'Factory Cost': settings.factory, Materials: settings.materials, Labor: settings.labor, Total: settings.unallocated};
            settings.sensitivity_fraction = settings.sensitivity_pct / 100;
            for (const key of ['factory','materials','labor','unallocated','sensitivity_pct']) delete settings[key];
            const edit = edits.scenarioForm;
            const result = (await api.estimateScenario(state.rows, settings)).estimate;
            if (edit !== edits.scenarioForm) return;
            const box = get('scenarioResult'); box.replaceChildren(); box.hidden = false;
            metric(box, [['Reference cost', money(result.reference_total)], ['Scenario estimate', money(result.estimated_total)], ['Cost per kW', money(result.cost_per_kw)]]);
            paragraph(box, result.validation.message);
            if (result.scenario_range) paragraph(box, 'User scenario range: ' + money(result.scenario_range.low) + ' to ' + money(result.scenario_range.high) + '. ' + result.scenario_range.interpretation);
            if (result.accuracy_range) {
                const r = result.accuracy_range;
                metric(box, [['AACE estimate class', String(r.class)], ['Narrow range', money(r.narrow.low) + ' to ' + money(r.narrow.high)], ['Wide range', money(r.wide.low) + ' to ' + money(r.wide.high)]]);
                paragraph(box, r.confidence_basis); paragraph(box, 'Source: ' + r.source);
                table(box, ['Accuracy range caveat'], r.caveats.map(c => [c]));
            }
            const missing = key => state.analysis.missing_component_counts?.[key] || 0;
            const unknown = key => missing(key) === state.analysis.cost_rows;
            table(box, ['Cost component', 'Estimated cost'], [...Object.entries(result.components).map(([k, v]) => [k, unknown(k) ? 'Not available' : missing(k) ? money(v) + ' known' : v]), ['Unallocated cost / source rounding', result.unallocated_or_rounding_cost]]);
            table(box, ['Driver varied', 'Low cost', 'High cost'], result.sensitivity.map(x => unknown(x.driver) ? [x.driver, 'Not available', 'Not available'] : [x.driver, x.low, x.high]));
            useConstructionCost(box, result, settings); saveResult(box, {settings, result}, 'scenario_estimate');
        });
    });
    get('trainingForm').addEventListener('submit', event => {
        state.records = []; get('statisticalResult').hidden = true;
        edits.statisticalForm = (edits.statisticalForm || 0) + 1;
        get('trainingStatus').textContent = 'No project outcomes loaded.';
        event.preventDefault(); run(async () => {
            const result = await api.processTrainingCSV(get('trainingFile').files[0]);
            state.records = result.records; get('statisticalResult').hidden = true;
            get('trainingStatus').textContent = result.independent_projects + ' independent project IDs loaded. At least six comparable projects are required.';
            if (state.records.length) for (const key of ['technology','currency','cost_scope','index_series']) field(get('statisticalForm'), key).value = state.records[0][key];
        });
    });
    get('statisticalForm').addEventListener('submit', event => {
        get('statisticalResult').hidden = true;
        event.preventDefault(); run(async () => {
            if (state.records.length < 6) throw new Error('Load at least six independent project outcomes. Account rows are not training projects.');
            const settings = values(event.currentTarget);
            const edit = edits.statisticalForm;
            const result = (await api.estimateStatistical(state.records, settings)).estimate;
            if (edit !== edits.statisticalForm) return;
            const box = get('statisticalResult'); box.replaceChildren(); box.hidden = false;
            metric(box, [['Estimated cost', money(result.estimated_total)], ['Validation MAPE', result.validation.mape_pct.toFixed(2) + '%'], ['Validation RMSE', money(result.validation.rmse)]]);
            paragraph(box, result.validation.message);
            if (result.validation.acceptable === false) paragraph(box, 'Validation error exceeds your acceptance threshold. This estimate should not be used as an accepted model.');
            table(box, ['Held-out project', 'Actual normalized cost', 'Predicted cost', 'Absolute error (%)'], result.validation.held_out_predictions.map(x => [x.project_id, x.actual_normalized_cost, x.predicted_normalized_cost, x.absolute_percentage_error]));
            if (result.validation.acceptable !== false) useConstructionCost(box, result, settings);
            saveResult(box, {settings, result}, 'validated_project_model');
        });
    });
    get('lifecycleForm').addEventListener('submit', event => {
        get('lifecycleResult').hidden = true;
        event.preventDefault(); run(async () => {
            const settings = values(event.currentTarget);
            settings.construction_schedule = JSON.parse(settings.construction_schedule);
            for (const key of ['capacity_factor','discount_rate','annual_degradation','opex_escalation','price_escalation']) if (key in settings) settings[key] /= 100;
            const edit = edits.lifecycleForm;
            const result = (await api.analyzeLifecycle(settings)).analysis;
            if (edit !== edits.lifecycleForm) return;
            const box = get('lifecycleResult'); box.replaceChildren(); box.hidden = false;
            metric(box, [['LCOE / MWh', money(result.lcoe_per_mwh)], ['NPV', money(result.npv)], ['IRR', result.irr === null ? 'Not unique / unavailable' : (result.irr * 100).toFixed(2) + '%']]);
            paragraph(box, result.validation.message);
            if (result.irr_note) paragraph(box, result.irr_note);
            paragraph(box, result.validation.capital_scope_note);
            paragraph(box, 'Year-0 construction, end-year discounting, 8,760 hours/year. Taxes, debt financing and subsidies are excluded.');
            table(box, ['Year', 'Generation (kWh)', 'Construction', 'Operating + fuel', 'Revenue', 'Net cash flow'], result.annual_cash_flows.map(x => [x.year, x.generation_kwh, x.construction_cost, x.operating_and_fuel_cost, x.revenue, x.net_cash_flow]));
            saveResult(box, {settings, result}, 'project_economics');
        });
    });
});
