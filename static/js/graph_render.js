let graphInitialized = false;
let activeGraphFocusName = '';
let activeGraphData = null;
let graphResizeBound = false;

function graphAuthHeaders() {
    const token = localStorage.getItem('tcm-gyn-auth-token') || '';
    return token ? { Authorization: `Bearer ${token}` } : {};
}

function graphFetch(url, options) {
    const opts = options || {};
    opts.headers = Object.assign({}, opts.headers || {}, graphAuthHeaders());
    return fetch(url, opts);
}

function initTCMGraph() {
    const kgModule = document.getElementById('module-kg');
    if (!kgModule) return;

    kgModule.innerHTML = `
        <div class="graph-toolbar">
            <div class="input-icon">
                <i class="fas fa-search"></i>
                <input type="text" id="diseaseInput" class="form-control" placeholder="输入疾病、证型、方剂或中药">
            </div>
            <button onclick="filterGraph()" class="primary-action">
                <i class="fas fa-filter"></i>筛选
            </button>
            <button onclick="resetGraph()" class="secondary-action">
                <i class="fas fa-rotate-left"></i>重置
            </button>
            <div class="graph-toolbar-meta">
                <label class="graph-toggle">
                    <input type="checkbox" id="graphLabelToggle">
                    <span>显示全部标签</span>
                </label>
                <label class="graph-toggle">
                    <input type="checkbox" id="graphEdgeLabelToggle">
                    <span>关系文字</span>
                </label>
                <label class="graph-toggle">
                    <span>节点间距</span>
                    <input type="range" id="graphSpacingRange" min="90" max="280" value="170">
                </label>
                <span class="text-muted small" id="graphMeta">点击节点查看名词解释</span>
            </div>
        </div>
        <div id="graph-container"></div>
        <div class="modal fade" id="explanationModal" tabindex="-1" aria-labelledby="expTitle" aria-hidden="true">
            <div class="modal-dialog modal-lg modal-dialog-scrollable">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title" id="expTitle">名词解释</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                    </div>
                    <div class="modal-body">
                        <p id="expContent" class="fs-6 lh-lg mb-0"></p>
                    </div>
                </div>
            </div>
        </div>
    `;

    if (!window.echarts) {
        const script = document.createElement('script');
        script.src = 'https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js';
        script.onload = loadFullGraph;
        document.head.appendChild(script);
    } else {
        loadFullGraph();
    }
    bindGraphToolbarControls();
    graphInitialized = true;
}

function bindGraphToolbarControls() {
    const labelToggle = document.getElementById('graphLabelToggle');
    if (labelToggle) {
        labelToggle.addEventListener('change', () => {
            if (activeGraphData) renderGraph(activeGraphData);
        });
    }
    const edgeLabelToggle = document.getElementById('graphEdgeLabelToggle');
    if (edgeLabelToggle) {
        edgeLabelToggle.addEventListener('change', () => {
            if (activeGraphData) renderGraph(activeGraphData);
        });
    }
    const spacing = document.getElementById('graphSpacingRange');
    if (spacing) {
        let timer = null;
        spacing.addEventListener('input', () => {
            clearTimeout(timer);
            timer = setTimeout(() => {
                if (activeGraphData) renderGraph(activeGraphData);
            }, 120);
        });
    }
}

function loadFullGraph() {
    const chartDom = document.getElementById('graph-container');
    if (!chartDom || !window.echarts) return;
    const chart = echarts.init(chartDom, null, { renderer: 'canvas' });
    window.tcmGraphChart = chart;

    graphFetch('/api/graph/data')
        .then(response => response.json())
        .then(res => {
            if (res.code === 200) {
                renderGraph(res.data);
            } else {
                renderGraphError(res.msg || '图谱加载失败');
            }
        })
        .catch(() => renderGraphError('图谱加载失败'));
}

function filterGraph(depth) {
    const input = document.getElementById('diseaseInput');
    const name = input ? input.value.trim() : '';
    if (!name) {
        alert('请输入筛选名称。');
        return;
    }
    activeGraphFocusName = name;
    const queryDepth = depth || 3;

    graphFetch(`/api/graph/filter/${encodeURIComponent(name)}?depth=${encodeURIComponent(queryDepth)}`)
        .then(res => res.json())
        .then(res => {
            if (res.code === 200) {
                renderGraph(res.data);
            } else {
                alert(res.msg || '未找到相关图谱数据');
            }
        })
        .catch(() => alert('筛选失败，请检查服务是否正常。'));
}

function resetGraph() {
    const input = document.getElementById('diseaseInput');
    if (input) input.value = '';
    activeGraphFocusName = '';
    loadFullGraph();
}

function renderGraph(graphData) {
    const chart = window.tcmGraphChart;
    if (!chart) return;
    activeGraphData = graphData;

    const categories = [
        { name: '疾病', itemStyle: { color: '#c15c45' } },
        { name: '证型', itemStyle: { color: '#196b5f' } },
        { name: '症状', itemStyle: { color: '#2f6f9f' } },
        { name: '舌脉', itemStyle: { color: '#7a6aaf' } },
        { name: '治法', itemStyle: { color: '#b98b2d' } },
        { name: '方剂', itemStyle: { color: '#d07382' } },
        { name: '中药', itemStyle: { color: '#5d8f66' } }
    ];
    const categoryIndex = {};
    categories.forEach((item, index) => categoryIndex[item.name] = index);

    const nodeCount = (graphData.nodes || []).length;
    const spacingControl = document.getElementById('graphSpacingRange');
    const spacingFactor = spacingControl ? Number(spacingControl.value) / 100 : 1.0;
    const labelToggle = document.getElementById('graphLabelToggle');
    const labelsAlwaysOn = labelToggle ? labelToggle.checked : true;

    const meta = document.getElementById('graphMeta');
    if (meta) meta.textContent = `节点 ${nodeCount} · 关系 ${(graphData.links || []).length} · 已按类型分层疏散，可拖拽微调`;

    const isLarge = nodeCount > 120;
    const baseRepulsion = isLarge ? 3200 : 1900;
    const baseEdgeMin = isLarge ? 230 : 170;
    const baseEdgeMax = isLarge ? 520 : 360;
    const edgeLabelToggle = document.getElementById('graphEdgeLabelToggle');
    const showEdgeLabels = edgeLabelToggle ? edgeLabelToggle.checked : false;
    const canvasWidth = Math.max(chart.getWidth ? chart.getWidth() : 1400, 1000);
    const canvasHeight = Math.max(chart.getHeight ? chart.getHeight() : 760, 640);
    const categorySlots = {
        '疾病': { x: 0.17, y: 0.26 },
        '证型': { x: 0.32, y: 0.52 },
        '症状': { x: 0.52, y: 0.24 },
        '舌脉': { x: 0.52, y: 0.78 },
        '治法': { x: 0.66, y: 0.42 },
        '方剂': { x: 0.78, y: 0.62 },
        '中药': { x: 0.90, y: 0.50 }
    };
    const categorySeen = {};

    const idSet = new Set();
    const graphNodes = (graphData.nodes || []).map((node, index) => {
        const rawCategory = node.category || node.label || '名词';
        const rawName = node.name || `节点${index + 1}`;
        const neo4jId = String(node.id);
        idSet.add(neo4jId);
        let size = 30;
        if (rawCategory === '疾病') size = 50;
        else if (rawCategory === '证型') size = 44;
        else if (rawCategory === '治法' || rawCategory === '方剂') size = 36;
        else if (rawCategory === '症状' || rawCategory === '舌脉') size = 28;
        else if (rawCategory === '中药') size = 24;
        const isFocused = activeGraphFocusName && rawName.indexOf(activeGraphFocusName) !== -1;
        if (isFocused) size += 18;

        const slot = categorySlots[rawCategory] || { x: 0.50, y: 0.50 };
        const seen = categorySeen[rawCategory] || 0;
        categorySeen[rawCategory] = seen + 1;
        const angle = seen * 2.399963229728653;
        const radius = 20 + Math.sqrt(seen + 1) * 15;
        const x = canvasWidth * slot.x + Math.cos(angle) * radius;
        const y = canvasHeight * slot.y + Math.sin(angle) * radius;

        const showHubLabel = !isLarge && (rawCategory === '疾病' || rawCategory === '证型');
        const showLabel = labelsAlwaysOn || isFocused || showHubLabel;
        return {
            id: neo4jId,
            name: neo4jId,
            displayName: rawName,
            shortName: shortGraphLabel(rawName),
            rawCategory: rawCategory,
            imageUrl: node.image_url || '',
            imagePage: node.image_page || '',
            category: categoryIndex[rawCategory] ?? 0,
            symbolSize: size,
            x,
            y,
            label: showLabel ? { show: true } : { show: false },
            itemStyle: isFocused ? {
                borderColor: '#111827',
                borderWidth: 4,
                shadowBlur: 14,
                shadowColor: 'rgba(17, 24, 39, 0.4)'
            } : undefined
        };
    });

    const graphLinks = (graphData.links || [])
        .map(link => ({
            source: String(link.source),
            target: String(link.target),
            name: link.name || link.relationship || ''
        }))
        .filter(link => idSet.has(link.source) && idSet.has(link.target));

    const option = {
        backgroundColor: '#ffffff',
        animation: !isLarge,
        animationDurationUpdate: 400,
        tooltip: {
            trigger: 'item',
            confine: true,
            formatter: function(params) {
                if (params.dataType === 'node') {
                    const image = params.data.imageUrl
                        ? `<div class="graph-tooltip-image"><img src="${escapeGraphHtml(params.data.imageUrl)}" alt=""></div>`
                        : '';
                    const page = params.data.imagePage
                        ? `<br>图片：${escapeGraphHtml(params.data.imagePage)}`
                        : '';
                    return `${image}节点：${escapeGraphHtml(params.data.displayName || params.name)}<br>类型：${escapeGraphHtml(params.data.rawCategory || '')}${page}`;
                }
                return `关系：${escapeGraphHtml(params.data.name || '')}`;
            }
        },
        legend: {
            top: 12,
            left: 16,
            data: categories.map(item => item.name)
        },
        series: [{
            type: 'graph',
            layout: 'force',
            roam: true,
            draggable: true,
            zoom: isLarge ? 0.45 : 0.72,
            scaleLimit: { min: 0.12, max: 5 },
            label: {
                show: true,
                position: 'right',
                fontSize: isLarge ? 10 : 11,
                color: '#1f2933',
                backgroundColor: 'rgba(255,255,255,0.86)',
                borderColor: '#d9e1e8',
                borderWidth: 1,
                borderRadius: 4,
                padding: [2, 5],
                lineHeight: 14,
                formatter: function(params) {
                    return wrapGraphLabel(params.data.displayName || params.name, 7);
                }
            },
            edgeLabel: {
                show: showEdgeLabels && !isLarge,
                fontSize: 9,
                color: '#7a8492',
                formatter: function(params) {
                    return params.data.name || '';
                }
            },
            force: {
                repulsion: baseRepulsion * spacingFactor,
                edgeLength: [baseEdgeMin * spacingFactor, baseEdgeMax * spacingFactor],
                gravity: isLarge ? 0.018 : 0.028,
                friction: 0.42,
                layoutAnimation: !isLarge
            },
            lineStyle: {
                color: '#aab4c1',
                width: 1,
                opacity: 0.46,
                curveness: 0.12
            },
            edgeSymbol: ['none', 'arrow'],
            edgeSymbolSize: [0, 6],
            emphasis: {
                focus: 'adjacency',
                label: { show: true },
                edgeLabel: { show: true },
                lineStyle: { width: 2.2, opacity: 1 },
                itemStyle: { shadowBlur: 16, shadowColor: 'rgba(0,0,0,0.25)' }
            },
            blur: {
                itemStyle: { opacity: 0.18 },
                lineStyle: { opacity: 0.08 },
                label: { show: false }
            },
            data: graphNodes,
            links: graphLinks,
            categories,
            progressive: 600,
            progressiveThreshold: 500,
            large: nodeCount > 300,
            largeThreshold: 300,
            silent: false
        }]
    };
    chart.clear();
    chart.setOption(option, true);
    setTimeout(function() { chart.resize(); }, 80);

    chart.off('click');
    chart.on('click', function(params) {
        if (params.dataType === 'node') {
            fetchExplanation(params.data.displayName || params.data.name);
        }
    });

    if (!graphResizeBound) {
        window.addEventListener('resize', () => {
            if (window.tcmGraphChart) window.tcmGraphChart.resize();
        });
        graphResizeBound = true;
    }
}

function fetchExplanation(name) {
    if (typeof showKnowledgeCard === 'function') {
        showKnowledgeCard(name);
        return;
    }
    graphFetch(`/api/explanation/${encodeURIComponent(name)}`)
        .then(res => res.json())
        .then(res => {
            if (res.code === 200) {
                document.getElementById('expTitle').innerText = name;
                document.getElementById('expContent').innerText = res.data;
                const modal = new bootstrap.Modal(document.getElementById('explanationModal'));
                modal.show();
            } else {
                alert('未找到该名词的详细解释。');
            }
        })
        .catch(() => alert('获取解释失败。'));
}

function shortGraphLabel(text) {
    const value = String(text || '');
    return value.length > 6 ? value.slice(0, 6) + '…' : value;
}

function escapeGraphHtml(value) {
    return String(value || '').replace(/[&<>"']/g, function(ch) {
        return ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;'
        })[ch];
    });
}

function wrapGraphLabel(text, lineSize) {
    const value = String(text || '');
    if (value.length <= lineSize) return value;
    const lines = [];
    for (let i = 0; i < value.length; i += lineSize) {
        lines.push(value.slice(i, i + lineSize));
    }
    return lines.join('\n');
}

function renderGraphError(message) {
    const container = document.getElementById('graph-container');
    if (!container) return;
    container.innerHTML = `
        <div class="empty-state">
            <i class="fas fa-circle-exclamation"></i>
            <h3>图谱加载失败</h3>
            <p>${message}</p>
        </div>
    `;
}
