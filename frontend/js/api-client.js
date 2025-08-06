/**
 * API Client for ACCERT-Plus Backend
 * Author: Daeho Chang
 * Organization: Argonne National Laboratory
 * Created: July 30, 2025
 */

class AccertPlusAPI {
    constructor(baseURL = 'http://localhost:8000') {
        this.baseURL = baseURL;
    }

    /**
     * Generic fetch wrapper with error handling
     */
    async fetchAPI(endpoint, options = {}) {
        try {
            const response = await fetch(`${this.baseURL}${endpoint}`, {
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers
                },
                ...options
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
            }

            return await response.json();
        } catch (error) {
            console.error(`API Error (${endpoint}):`, error);
            throw error;
        }
    }

    /**
     * Process CSV file upload
     */
    async processCSV(file, dataType = 'msbr') {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('data_type', dataType);

        try {
            const response = await fetch(`${this.baseURL}/api/process-csv`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
            }

            return await response.json();
        } catch (error) {
            console.error('CSV Processing Error:', error);
            throw error;
        }
    }

    /**
     * Process ACCERT output file upload
     */
    async processACCERT(file) {
        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch(`${this.baseURL}/api/process-accert`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
            }

            return await response.json();
        } catch (error) {
            console.error('ACCERT Processing Error:', error);
            throw error;
        }
    }

    /**
     * Calculate metrics and totals
     */
    async calculateMetrics(data, useLeafOnly = true, electricalOutputMW = 0, thermalOutputMW = 0) {
        return this.fetchAPI('/api/calculate-metrics', {
            method: 'POST',
            body: JSON.stringify({
                data: data,
                use_leaf_only: useLeafOnly,
                electrical_output_mw: electricalOutputMW,
                thermal_output_mw: thermalOutputMW
            })
        });
    }

    /**
     * Group data by category or level
     */
    async groupData(data, groupBy = 'category', useLeafOnly = true) {
        return this.fetchAPI('/api/group-data', {
            method: 'POST',
            body: JSON.stringify({
                data: data,
                group_by: groupBy,
                use_leaf_only: useLeafOnly
            })
        });
    }

    /**
     * Build hierarchical structure
     */
    async buildHierarchy(data, dataType = 'msbr') {
        return this.fetchAPI('/api/build-hierarchy', {
            method: 'POST',
            body: JSON.stringify({
                data: data,
                data_type: dataType
            })
        });
    }

    /**
     * Generate chart data
     */
    async generateChartData(data, chartBy = 'category', costType = 'total', selectedCategories = null) {
        return this.fetchAPI('/api/generate-chart-data', {
            method: 'POST',
            body: JSON.stringify({
                data: data,
                chart_by: chartBy,
                cost_type: costType,
                selected_categories: selectedCategories
            })
        });
    }

    /**
     * Calculate account percentages
     */
    async calculatePercentages(accountNo, itemData, allData) {
        const formData = new FormData();
        formData.append('account_no', accountNo);
        formData.append('item_data', JSON.stringify(itemData));
        formData.append('all_data', JSON.stringify(allData));

        try {
            const response = await fetch(`${this.baseURL}/api/calculate-percentages`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
            }

            return await response.json();
        } catch (error) {
            console.error('Percentage Calculation Error:', error);
            throw error;
        }
    }

    /**
     * Generate chart data for visualization
     */
    async generateChartData(data, chartType = 'pie', costType = 'total', groupBy = 'category') {
        return this.fetchAPI('/api/generate-chart-data', {
            method: 'POST',
            body: JSON.stringify({
                data: data,
                chart_type: chartType,
                cost_type: costType,
                group_by: groupBy
            })
        });
    }

    /**
     * Health check
     */
    async healthCheck() {
        return this.fetchAPI('/api/health');
    }
}

// Global API instance
const accertAPI = new AccertPlusAPI();

// Utility functions for backward compatibility with existing frontend code
window.AccertUtils = {
    formatValue: function(value, includeSymbol = true) {
        if (value === 0 || isNaN(value)) {
            return includeSymbol ? '$0' : '0';
        }
        
        const absValue = Math.abs(value);
        let formattedValue, suffix;
        
        if (absValue >= 1000000000) {
            formattedValue = (value / 1000000000).toFixed(2);
            suffix = 'B';
        } else if (absValue >= 1000000) {
            formattedValue = (value / 1000000).toFixed(2);
            suffix = 'M';
        } else if (absValue >= 1000) {
            formattedValue = (value / 1000).toFixed(2);
            suffix = 'K';
        } else {
            formattedValue = value.toFixed(2);
            suffix = '';
        }
        
        formattedValue = parseFloat(formattedValue).toString();
        
        if (includeSymbol) {
            return `$${formattedValue}${suffix}`;
        } else {
            return `${formattedValue}${suffix}`;
        }
    },

    categorizeAccount: function(accountNo) {
        if (!accountNo) return 'Other';
        
        const accountStr = accountNo.toString();
        
        if (accountStr.startsWith('20')) return 'Land and Structures';
        if (accountStr.startsWith('21')) return 'Structures and Site Facilities';
        if (accountStr.startsWith('22')) return 'Reactor Plant Equipment';
        if (accountStr.startsWith('23')) return 'Turbine Plant Equipment';
        if (accountStr.startsWith('24')) return 'Electrical Plant Equipment';
        if (accountStr.startsWith('25')) return 'Miscellaneous Plant Equipment';
        if (accountStr.startsWith('26')) return 'Special Materials';
        if (accountStr.startsWith('91')) return 'Indirect Costs';
        if (accountStr.startsWith('92')) return 'Engineering and Home Office';
        if (accountStr.startsWith('93')) return 'Insurance and Taxes';
        if (accountStr.startsWith('94')) return 'Interest During Construction';
        
        return 'Other';
    }
};