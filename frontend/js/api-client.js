/**
 * Shared ACCERT API client. Same origin by default; file:// and *.github.io
 * fall back to http://localhost:8000; ACCERT_API_BASE_URL overrides.
 */
class AccertPlusAPI {
    constructor(baseURL = window.ACCERT_API_BASE_URL ??
        (window.location?.protocol === 'file:' || /\.github\.io$/i.test(window.location?.hostname ?? '')
            ? 'http://localhost:8000' : '')) {
        this.baseURL = baseURL;
    }

    async fetchAPI(endpoint, options = {}) {
        const {headers, ...rest} = options;
        const response = await fetch(this.baseURL + endpoint, {
            ...rest, headers: {'Content-Type': 'application/json', ...headers}
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok) {
            const detail = Array.isArray(result.detail)
                ? result.detail.map(x => ((x.loc || []).join('.') + ': ' + x.msg)).join('; ')
                : result.detail || ('HTTP ' + response.status);
            throw new Error(detail);
        }
        return result;
    }

    async upload(endpoint, file, fields = {}) {
        const form = new FormData();
        form.append('file', file);
        for (const [key, value] of Object.entries(fields)) form.append(key, value);
        const response = await fetch(this.baseURL + endpoint, {method: 'POST', body: form});
        const result = await response.json().catch(() => ({}));
        if (!response.ok) {
            const detail = Array.isArray(result.detail) ? result.detail.map(x => x.msg).join('; ') : result.detail;
            throw new Error(detail || ('HTTP ' + response.status));
        }
        return result;
    }

    processCSV(file, dataType = 'msbr') { return this.upload('/api/process-csv', file, {data_type: dataType}); }
    processACCERT(file) { return this.upload('/api/process-accert', file); }
    processTrainingCSV(file) { return this.upload('/api/process-training-csv', file); }
    post(endpoint, body) { return this.fetchAPI(endpoint, {method: 'POST', body: JSON.stringify(body)}); }
    calculateMetrics(data, useLeafOnly = true, electricalOutputMW = null, thermalOutputMW = null) {
        return this.post('/api/calculate-metrics', {data, use_leaf_only: useLeafOnly,
            electrical_output_mw: electricalOutputMW, thermal_output_mw: thermalOutputMW});
    }
    analyzeCostData(data) { return this.post('/api/analyze-cost-data', {data}); }
    groupData(data, groupBy = 'category', useLeafOnly = true) {
        return this.post('/api/group-data', {data, group_by: groupBy, use_leaf_only: useLeafOnly});
    }
    buildHierarchy(data, dataType = 'msbr') {
        return this.post('/api/build-hierarchy', {data, data_type: dataType});
    }
    generateChartData(data, chartType = 'pie', costType = 'total', groupBy = 'category', useLeafOnly = true, selectedRowIds = null) {
        return this.post('/api/generate-chart-data', {data, chart_type: chartType, cost_type: costType,
            group_by: groupBy, use_leaf_only: useLeafOnly, selected_row_ids: selectedRowIds});
    }
    calculatePercentages(accountNo, itemData, allData) {
        const form = new FormData();
        form.append('account_no', accountNo);
        form.append('item_data', JSON.stringify(itemData));
        form.append('all_data', JSON.stringify(allData));
        return fetch(this.baseURL + '/api/calculate-percentages', {method: 'POST', body: form})
            .then(async response => {
                const result = await response.json();
                if (!response.ok) throw new Error(result.detail || 'Percentage calculation failed');
                return result;
            });
    }
    estimateScenario(data, settings) { return this.post('/api/estimate-scenario', {...settings, data}); }
    estimateStatistical(records, settings) { return this.post('/api/estimate-statistical', {...settings, records}); }
    analyzeLifecycle(settings) { return this.post('/api/analyze-lifecycle', settings); }
    healthCheck() { return this.fetchAPI('/api/health'); }
}
const accertAPI = new AccertPlusAPI();

window.AccertUtils = {
    formatValue(value, includeSymbol = true) {
        if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
        value = Number(value);
        const magnitude = Math.abs(value);
        const [divisor, suffix] = magnitude >= 1e9 ? [1e9, 'B'] :
            magnitude >= 1e6 ? [1e6, 'M'] : magnitude >= 1e3 ? [1e3, 'K'] : [1, ''];
        return (includeSymbol ? '$' : '') + Number((value / divisor).toFixed(2)) + suffix;
    },
    exportCSV(rows, dataType = 'msbr') {
        const fields = dataType === 'ahtr'
            ? [['Account', 'Account No.'], ['Account Description', 'Item'], ['Factory Cost', 'Factory Cost'],
               ['Site Labor Cost', 'Labor'], ['Site Material Cost', 'Materials'], ['Total Cost', 'Total']]
            : [['Account No.', 'Account No.'], ['Item', 'Item'], ['Materials', 'Materials'], ['Labor', 'Labor'], ['Total', 'Total']];
        if (dataType !== 'ahtr' && rows.some(r => r['Factory Cost'] !== null && r['Factory Cost'] !== undefined))
            fields.splice(2, 0, ['Factory Cost', 'Factory Cost']);
        for (const field of ['Row ID', 'Row Type', 'Parent', 'Context Account', 'Source Line'])
            fields.push([field, field]);
        const escape = value => {
            const text = value === null || value === undefined ? '' : String(value);
            return /[",\r\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
        };
        return [fields.map(([name]) => escape(name)).join(','),
            ...rows.map(row => fields.map(([,key]) => escape(row[key])).join(','))].join('\r\n');
    },
    downloadCSV(rows, dataType, filename) {
        const blob = new Blob([this.exportCSV(rows, dataType)], {type: 'text/csv;charset=utf-8'});
        const url = window.URL.createObjectURL(blob);
        const anchor = document.createElement('a');
        anchor.href = url;
        anchor.download = filename || (dataType + '_cost_data.csv');
        anchor.click();
        window.URL.revokeObjectURL(url);
    },
    warningText(result) {
        const messages = result.warnings || result.analysis?.blocking_issues || [];
        return messages.map(x => x.message).join('\n');
    },
    categorizeAccount(accountNo) {
        const labels = {'20':'Land and Structures','21':'Structures and Site Facilities',
            '22':'Reactor Plant Equipment','23':'Turbine Plant Equipment','24':'Electrical Plant Equipment',
            '25':'Miscellaneous Plant Equipment','26':'Special Materials','91':'Indirect Costs',
            '92':'Engineering and Home Office','93':'Insurance and Taxes','94':'Interest During Construction'};
        return labels[String(accountNo || '').slice(0,2)] || 'Other';
    }
};
