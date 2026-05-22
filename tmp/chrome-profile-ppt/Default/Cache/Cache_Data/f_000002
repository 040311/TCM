let lastAgentResult = null;
let qaConversationHistory = [];
let qaDialogueHistory = [];
let activeQAMode = 'auto';
const QA_CONTEXT_TOKEN_LIMIT = 200000;
const QA_DIALOGUE_STORAGE_KEY = 'tcm-gyn-qa-dialogue-v1';

$(document).ready(function() {
    $('.nav-link-custom').on('click', function(e) {
        e.preventDefault();
        const targetId = $(this).data('target');
        activateModule(targetId);
    });

    $('#search-qa-btn').on('click', doQASearch);
    $('#search-qa-input').on('keypress', function(e) {
        if (e.which === 13) doQASearch();
    });
    $('#continue-qa-btn').on('click', function() { doQAAgent('continue'); });
    $('#final-qa-btn').on('click', function() { doQAAgent('final'); });
    $('#chat-continue-btn').on('click', function() { submitChatComposer('continue'); });
    $('#chat-final-btn').on('click', function() { submitChatComposer('final'); });
    $('#rebuild-db-btn').on('click', rebuildDatabase);
    $('#clear-qa-context-btn').on('click', clearQAContext);
    $('#chat-clear-btn').on('click', clearQAContext);

    $('#qa-chat-input').on('keydown', function(e) {
        if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            submitChatComposer('continue');
        }
    }).on('input', function() {
        autoSizeTextarea(this, 240);
    });

    $('#patient-description-input').on('input', function() {
        autoSizeTextarea(this, 320);
    });

    $(document).on('click', '.agent-mode-btn', function() {
        $('.agent-mode-btn').removeClass('active');
        $(this).addClass('active');
        activeQAMode = $(this).data('mode') || 'auto';
    });

    $(document).on('click', '.question-chip', function() {
        $('#patient-description-input').val($(this).data('question') || $(this).text());
        showModule('module-qa');
    });

    $(document).on('click', '.followup-chip', function() {
        $('#patient-description-input').val($(this).data('question') || $(this).text());
        showModule('module-qa');
        $('#patient-description-input').trigger('focus');
    });

    $(document).on('click', '.collect-case-btn', function() {
        const sessionId = $(this).data('session-id');
        addCollection(sessionId);
    });

    $(document).on('click', '.example-card', function() {
        const prompt = $(this).data('prompt') || $(this).find('span').text();
        $('#patient-description-input').val(prompt);
        autoSizeTextarea(document.getElementById('patient-description-input'), 320);
        $('#patient-description-input').trigger('focus');
    });

    $(document).on('click', '.delete-collection-btn', function() {
        const favoriteId = $(this).data('id');
        deleteCollection(favoriteId);
    });

    loadStats();
    restoreQADialogue();
    loadLLMDefaults();
    loadQAOptions();
    loadRecommendations();
});

function activateModule(targetId) {
    $('.nav-link-custom').removeClass('active');
    $(`.nav-link-custom[data-target="${targetId}"]`).addClass('active');
    $('.module-section').hide();
    $('#' + targetId).fadeIn(160);

    if (targetId === 'module-kg' && typeof initTCMGraph === 'function') {
        initTCMGraph();
    }
    if (targetId === 'module-collection') {
        loadCollections();
    }
    if (targetId === 'module-home') {
        loadStats();
    }
}

function showModule(targetId) {
    activateModule(targetId);
}

function switchQAMode(mode) {
    $('.mode-switch-btn').removeClass('active');
    $('#btn-mode-' + mode).addClass('active');

    if (mode === 'search') {
        $('#qa-mode-search').show();
        $('#qa-mode-reason').hide();
    } else {
        $('#qa-mode-reason').show();
        $('#qa-mode-search').hide();
    }
}

function loadStats() {
    $.get('/api/stats')
        .done(function(res) {
            if (res.code !== 200) return;
            $('#stat-records').text(res.data.records);
            $('#stat-entities').text(res.data.entities);
            $('#stat-triples').text(res.data.triples);
            $('#stat-favorites').text(res.data.favorites);
        });
}

function rebuildDatabase() {
    if (!confirm('确认根据本地 CSV 和名词解释重建数据库？')) return;
    const btn = $('#rebuild-db-btn');
    btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin"></i>');
    $.ajax({
        url: '/api/database/rebuild',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({})
    }).done(function(res) {
        if (res.code === 200) {
            loadStats();
            loadQAOptions();
            alert('数据库已重建。');
        } else {
            alert(res.msg || '重建失败');
        }
    }).fail(function(err) {
        alert(getErrorMessage(err, '重建失败'));
    }).always(function() {
        btn.prop('disabled', false).html('<i class="fas fa-rotate"></i>');
    });
}

function loadQAOptions() {
    $.get('/api/qa/options')
        .done(function(res) {
            if (res.code !== 200) return;
            fillGroupedSelect($('.select2-symptoms'), res.data.symptom_groups || []);
            fillGroupedSelect($('.select2-tongue-pulse'), res.data.tongue_pulse_groups || []);
            if ($.fn.select2) {
                $('.select2-symptoms').select2({
                    theme: 'bootstrap-5',
                    placeholder: '按疾病分组选择症状，也可直接输入',
                    tags: true,
                    allowClear: true,
                    width: '100%'
                });
                $('.select2-tongue-pulse').select2({
                    theme: 'bootstrap-5',
                    placeholder: '选择舌质、舌苔或脉象',
                    tags: true,
                    allowClear: true,
                    width: '100%'
                });
            }
        });
}

function loadLLMDefaults() {
    $.get('/api/qa/llm-defaults')
        .done(function(res) {
            if (res.code !== 200 || !res.data) return;
            $('#use-llm-toggle').prop('checked', Boolean(res.data.enabled));
            $('#llm-model-input').val(res.data.model || 'mimo-v2.5-pro');
            $('#llm-base-url-input').val(res.data.baseUrl || 'https://api.xiaomimimo.com/v1');
            $('#llm-api-key-input').val('');
            if (res.data.hasApiKey) {
                const keyName = res.data.apiKeyName ? `（${res.data.apiKeyName}）` : '';
                const masked = res.data.apiKeyMasked ? `：${res.data.apiKeyMasked}` : '';
                $('#llm-api-key-input').attr('placeholder', `已加载本地 Mimo Key${keyName}${masked}`);
                $('#llm-key-status').text('将由后端使用本地 Mimo 配置调用，页面不回显完整密钥。');
            } else {
                $('#llm-api-key-input').attr('placeholder', '可填入 sk-...');
                $('#llm-key-status').text('未检测到本地 Key，可在此临时输入。');
            }
        });
}

function fillGroupedSelect(select, groups) {
    if ($.fn.select2 && select.data('select2')) {
        select.select2('destroy');
    }
    select.empty();
    groups.forEach(function(group) {
        const optgroup = $('<optgroup>').attr('label', group.label);
        (group.options || []).forEach(function(item) {
            const option = new Option(item.label || item.value, item.value, false, false);
            if (item.hint) option.title = item.hint;
            optgroup.append(option);
        });
        select.append(optgroup);
    });
}

function loadRecommendations() {
    $.get('/api/qa/recommendations')
        .done(function(res) {
            if (res.code !== 200 || !res.data) return;
            renderRecommendations(res.data);
        });
}

function renderRecommendations(groups) {
    const html = Object.keys(groups).map(function(groupName) {
        const chips = (groups[groupName] || []).map(function(question) {
            return `<button type="button" class="question-chip" data-question="${escapeHtml(question)}">${escapeHtml(question)}</button>`;
        }).join('');
        return `
            <div class="recommendation-group">
                <div class="recommendation-title">${escapeHtml(groupName)}</div>
                <div class="recommendation-chips">${chips}</div>
            </div>
        `;
    }).join('');
    $('#qa-recommendation-box').html(html);
}

function restoreQADialogue() {
    try {
        const saved = JSON.parse(localStorage.getItem(QA_DIALOGUE_STORAGE_KEY) || '{}');
        qaConversationHistory = Array.isArray(saved.conversationHistory) ? saved.conversationHistory : [];
        qaDialogueHistory = Array.isArray(saved.dialogueHistory) ? saved.dialogueHistory : [];
        lastAgentResult = saved.lastAgentResult || null;
    } catch (err) {
        qaConversationHistory = [];
        qaDialogueHistory = [];
        lastAgentResult = null;
    }
    renderDialogueHistory();
}

function persistQADialogue() {
    const payload = {
        conversationHistory: trimConversationHistory(qaConversationHistory, QA_CONTEXT_TOKEN_LIMIT),
        dialogueHistory: qaDialogueHistory.slice(-80),
        lastAgentResult
    };
    try {
        localStorage.setItem(QA_DIALOGUE_STORAGE_KEY, JSON.stringify(payload));
    } catch (err) {
        // 历史过大时仍保留当前页面内的长对话，不阻断问答流程。
    }
}

function submitChatComposer(answerMode) {
    const text = $('#qa-chat-input').val().trim();
    if (!text && answerMode !== 'final') {
        $('#qa-chat-input').focus();
        return;
    }
    doQAAgent(answerMode, text);
    $('#qa-chat-input').val('');
    autoSizeTextarea(document.getElementById('qa-chat-input'), 240);
}

function clearQAContext() {
    qaConversationHistory = [];
    qaDialogueHistory = [];
    lastAgentResult = null;
    $('#patient-description-input').val('');
    $('#qa-chat-input').val('');
    $('.select2-symptoms').val(null).trigger('change');
    $('.select2-tongue-pulse').val(null).trigger('change');
    $('#tongue-pulse-extra-input').val('');
    localStorage.removeItem(QA_DIALOGUE_STORAGE_KEY);
    renderDialogueHistory();
}

function doQAAgent(answerMode, explicitQuestion) {
    const question = (explicitQuestion != null ? explicitQuestion : $('#patient-description-input').val()).trim();
    const symptoms = $('.select2-symptoms').val() || [];
    const tonguePulseSelected = $('.select2-tongue-pulse').val() || [];
    const tonguePulseExtra = $('#tongue-pulse-extra-input').val().trim();
    const tonguePulse = tonguePulseSelected.concat(tonguePulseExtra ? [tonguePulseExtra] : []).join('，');
    const useLLM = $('#use-llm-toggle').is(':checked');
    const model = $('#llm-model-input').val().trim();
    const baseUrl = $('#llm-base-url-input').val().trim();
    const apiKey = $('#llm-api-key-input').val().trim();

    const hasHistory = qaConversationHistory.length > 0;
    if (!question && symptoms.length === 0 && !tonguePulse && !(answerMode === 'final' && hasHistory)) {
        alert(answerMode === 'final' ? '请先输入病例信息或完成至少一轮问答。' : '请至少填写一项病例信息。');
        return;
    }

    const modeText = answerMode === 'final' ? '生成最终推理报告' : '继续问诊并生成追问';
    const userTurn = buildUserTurn(question, symptoms, tonguePulse) || '基于以上长对话生成最终推理结果';
    setQAWorking(true);
    renderDialogueHistory({ userTurn, modeText, answerMode });
    qaConversationHistory = trimConversationHistory(qaConversationHistory, QA_CONTEXT_TOKEN_LIMIT);
    $.ajax({
        url: '/api/qa/agent',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            question,
            symptoms,
            tonguePulse,
            qaMode: activeQAMode,
            useLLM,
            model,
            baseUrl,
            apiKey,
            answerMode,
            history: qaConversationHistory
        })
    }).done(function(res) {
        if (res.code === 200) {
            lastAgentResult = res.data;
            qaConversationHistory.push({ role: 'user', content: userTurn });
            qaConversationHistory.push({
                role: 'assistant',
                content: buildAssistantHistoryContent(res.data)
            });
            qaConversationHistory = trimConversationHistory(qaConversationHistory, QA_CONTEXT_TOKEN_LIMIT);
            qaDialogueHistory.push({
                role: 'user',
                content: userTurn,
                answerMode,
                createdAt: new Date().toISOString()
            });
            qaDialogueHistory.push({
                role: 'assistant',
                content: buildAssistantHistoryContent(res.data),
                answerMode,
                result: res.data,
                createdAt: new Date().toISOString()
            });
            qaDialogueHistory = qaDialogueHistory.slice(-80);
            $('#qa-chat-input').val('');
            persistQADialogue();
            renderAgentResult(res.data);
            loadStats();
        } else {
            renderReasonError(res.msg || '推理失败', userTurn, answerMode);
        }
    }).fail(function(err) {
        renderReasonError(getErrorMessage(err, '推理失败'), userTurn, answerMode);
    }).always(function() {
        setQAWorking(false);
    });
}

function estimateTokens(text) {
    const value = String(text || '');
    let ascii = 0;
    for (const ch of value) {
        if (ch.charCodeAt(0) < 128) ascii += 1;
    }
    const nonAscii = value.length - ascii;
    return nonAscii + Math.ceil(ascii / 4);
}

function trimConversationHistory(history, limit) {
    let total = 0;
    const kept = [];
    for (let i = history.length - 1; i >= 0; i -= 1) {
        const item = history[i] || {};
        const content = item.content || '';
        const cost = estimateTokens(item.role || '') + estimateTokens(content) + 8;
        if (kept.length && total + cost > limit) break;
        total += cost;
        kept.push({ role: item.role || 'user', content });
    }
    return kept.reverse();
}

function formatFollowupHistory(items) {
    if (!items.length) return '';
    return '推荐追问：' + items.map(function(item) {
        return item.question || item;
    }).join('；');
}

function buildUserTurn(question, symptoms, tonguePulse) {
    const parts = [];
    if (question) parts.push(question);
    if (symptoms.length) parts.push('症状：' + symptoms.join('、'));
    if (tonguePulse) parts.push('舌脉：' + tonguePulse);
    return parts.join('\n');
}

function buildAssistantHistoryContent(data) {
    const summary = data.summary || {};
    return [
        summary.reasoning_result,
        summary.medication_advice,
        summary.lifestyle_advice,
        summary.disclaimer,
        formatFollowupHistory(data.follow_up_questions || [])
    ].filter(Boolean).join('\n');
}

function setQAWorking(isWorking) {
    $('#continue-qa-btn, #final-qa-btn, #chat-continue-btn, #chat-final-btn').prop('disabled', isWorking);
    if (isWorking) {
        $('#chat-continue-btn').html('<i class="fas fa-spinner fa-spin"></i>发送中');
        $('#chat-final-btn').html('<i class="fas fa-spinner fa-spin"></i>生成中');
    } else {
        $('#chat-continue-btn').html('<i class="fas fa-paper-plane"></i>发送');
        $('#chat-final-btn').html('<i class="fas fa-file-medical"></i>生成最终推理');
    }
}

function renderDialogueHistory(pending) {
    const userTurns = qaDialogueHistory.filter(function(item) { return item.role === 'user'; }).length;
    const tokenCount = estimateTokens(qaConversationHistory.map(function(item) { return item.content || ''; }).join('\n'));
    $('#qa-history-meta').text(userTurns ? `${userTurns} 轮对话 · 上下文约 ${tokenCount} token` : '暂无历史对话');

    const messages = qaDialogueHistory.map(renderDialogueMessage);
    if (pending) {
        messages.push(renderDialogueMessage({
            role: 'user',
            content: pending.userTurn,
            answerMode: pending.answerMode,
            createdAt: new Date().toISOString()
        }));
        messages.push(`
            <div class="chat-message assistant">
                <div class="chat-avatar"><i class="fas fa-leaf"></i></div>
                <div class="message-bubble">
                    <div class="message-meta">中医妇科助手 · ${escapeHtml(pending.modeText)}</div>
                    <div class="thinking-line">
                        <span class="thinking-dots"><span></span><span></span><span></span></span>
                        <span>读取长对话上下文，正在检索图谱并组织答案</span>
                    </div>
                </div>
            </div>
        `);
    }

    if (!messages.length) {
        $('#reason-result-box').addClass('empty-chat').html(renderEmptyChat());
        return;
    }

    $('#reason-result-box').removeClass('empty-chat').html(messages.join(''));
    const box = document.getElementById('reason-result-box');
    if (box) box.scrollTop = box.scrollHeight;
}

function renderEmptyChat() {
    const examples = [
        { title: '辨证推理', body: '经前小腹胀痛，乳房胀痛，经血色紫暗有块，情绪郁闷，舌质紫暗，脉弦。' },
        { title: '疾病查询', body: '月经过少常见证型有哪些？分别有什么舌脉特征？' },
        { title: '方剂查询', body: '逍遥散适合哪些妇科证型？组成中药是什么？' },
        { title: '中药反查', body: '当归、川芎、桃仁、红花常用于哪些方剂？' }
    ];
    const cards = examples.map(function(item) {
        return `<button type="button" class="example-card" data-prompt="${escapeHtml(item.body)}">
            <strong>${escapeHtml(item.title)}</strong>
            <span>${escapeHtml(item.body)}</span>
        </button>`;
    }).join('');
    return `
        <i class="fas fa-comments"></i>
        <h3>开始一次问诊对话</h3>
        <p>可以连续补充问诊信息，系统会保留上下文并在最终推理时汇总。</p>
        <div class="example-prompts">${cards}</div>
    `;
}

function renderDialogueMessage(item) {
    const modeLabel = item.answerMode === 'final' ? '最终推理' : '继续问诊';
    const timeText = formatTime(item.createdAt);
    if (item.role === 'user') {
        return `
            <div class="chat-message user">
                <div class="chat-avatar"><i class="fas fa-user"></i></div>
                <div class="message-bubble">
                    <div class="message-meta">你 · ${escapeHtml(modeLabel)}${timeText ? ` · ${escapeHtml(timeText)}` : ''}</div>
                    <div class="message-text">${escapeHtml(item.content || '')}</div>
                </div>
            </div>
        `;
    }
    if (item.error) {
        return `
            <div class="chat-message assistant">
                <div class="chat-avatar"><i class="fas fa-triangle-exclamation"></i></div>
                <div class="message-bubble error-bubble">
                    <div class="message-meta">中医妇科助手</div>
                    <div class="message-text">${escapeHtml(item.content || '推理失败')}</div>
                </div>
            </div>
        `;
    }
    return `
        <div class="chat-message assistant ${item.answerMode === 'final' ? 'final-message' : ''}">
            <div class="chat-avatar"><i class="fas fa-leaf"></i></div>
            <div class="message-bubble">
                <div class="message-meta">中医妇科助手 · ${escapeHtml(modeLabel)}${timeText ? ` · ${escapeHtml(timeText)}` : ''}</div>
                ${item.result ? renderAssistantReport(item.result) : `<div class="message-text">${escapeHtml(item.content || '')}</div>`}
            </div>
        </div>
    `;
}

function renderAgentResult(data) {
    renderDialogueHistory();
}

function renderAssistantReport(data) {
    const summary = data.summary || {};
    const top = (data.candidates || [])[0] || {};
    const intentLabel = data.intent ? (data.intent.label || data.intent.intent || '自动') : '自动';
    const modelLabel = data.llm_used ? `大模型增强：${escapeHtml(data.model)}` : '本地 GraphRAG 规则';
    const candidateHtml = (data.candidates || []).slice(0, 4).map(function(item, index) {
        return `
            <div class="candidate-item">
                <strong>${index + 1}. ${escapeHtml(item.disease)} - ${escapeHtml(item.syndrome)}</strong>
                <div class="mt-1">
                    方剂：${escapeHtml(item.formula || '未记录')}；
                    匹配度：${escapeHtml(item.match_level || '低')} ${escapeHtml(item.match_percent || 0)}%；
                    评分：${escapeHtml(item.score)}
                </div>
                <div class="badge-row mt-2">${formatTags(item.evidence || [])}</div>
            </div>
        `;
    }).join('');
    const traceHtml = (data.retrieval_trace || []).map(function(item) {
        return `
            <div class="trace-item">
                <span>${escapeHtml(item.layer)}</span>
                <strong>${escapeHtml(item.status)}</strong>
                <p>${escapeHtml(item.detail || '')}</p>
            </div>
        `;
    }).join('');
    const followupHtml = renderFollowupQuestions(data.follow_up_questions || []);
    const titlePrefix = data.answer_mode === 'final' ? '最终推理结果' : '问诊推理结果';

    return `
        <div class="result-card assistant-report">
            <div class="result-header">
                <div>
                    <div class="result-title">${escapeHtml(titlePrefix)}：${escapeHtml(top.disease || '候选疾病')} - ${escapeHtml(top.syndrome || '候选证型')}</div>
                    <div class="badge-row">
                        <span class="tag">${escapeHtml(intentLabel)}</span>
                        <span class="tag">${modelLabel}</span>
                        <span class="tag">方剂：${escapeHtml(top.formula || '未匹配')}</span>
                        ${data.llm_error ? `<span class="tag warning-tag">${escapeHtml(data.llm_error)}</span>` : ''}
                    </div>
                </div>
                <button class="secondary-action collect-case-btn" data-session-id="${escapeHtml(data.session_id)}">
                    <i class="fas fa-star"></i>收藏总结
                </button>
            </div>

            <div class="summary-grid">
                <div class="summary-block full">
                    <h4>用户描述</h4>
                    <p>${escapeHtml(data.user_description || '未填写')}</p>
                </div>
                <div class="summary-block">
                    <h4>推理结果</h4>
                    <p>${escapeHtml(summary.reasoning_result || '')}</p>
                </div>
                <div class="summary-block">
                    <h4>图谱诊疗链</h4>
                    <p>${escapeHtml(summary.medication_advice || '')}</p>
                </div>
                <div class="summary-block full">
                    <h4>还需补充</h4>
                    <p>${escapeHtml(summary.lifestyle_advice || '')}</p>
                </div>
                <div class="summary-block full">
                    <h4>安全提示</h4>
                    <p>${escapeHtml(summary.disclaimer || '')}</p>
                </div>
            </div>

            <div class="trace-list">
                ${traceHtml}
            </div>

            ${followupHtml}

            <div class="candidate-list">
                ${candidateHtml}
            </div>
        </div>
    `;
}

function renderFollowupQuestions(items) {
    if (!items.length) return '';
    const html = items.map(function(item, index) {
        const question = item.question || item;
        return `
            <button type="button" class="followup-chip" data-question="${escapeHtml(question)}">
                <strong>${index + 1}</strong>
                <span>${escapeHtml(question)}</span>
                <small>${escapeHtml(item.purpose || '')}</small>
            </button>
        `;
    }).join('');
    return `
        <div class="followup-panel">
            <div class="followup-head">
                <h4>推荐追问</h4>
                <span>点击问题可带入下一轮问诊</span>
            </div>
            <div class="followup-list">${html}</div>
        </div>
    `;
}

function renderReasonError(message, userTurn, answerMode) {
    if (userTurn) {
        qaDialogueHistory.push({
            role: 'user',
            content: userTurn,
            answerMode,
            createdAt: new Date().toISOString()
        });
    }
    qaDialogueHistory.push({
        role: 'assistant',
        content: message,
        error: true,
        createdAt: new Date().toISOString()
    });
    persistQADialogue();
    renderDialogueHistory();
}

function doQASearch() {
    const keyword = $('#search-qa-input').val().trim();
    const searchType = $('input[name="searchType"]:checked').val();
    const matchMode = $('input[name="matchMode"]:checked').val();

    if (!keyword) {
        alert('请输入查询关键词。');
        return;
    }

    $('#search-result-box').removeClass('empty-state').html(`
        <div class="empty-state">
            <div class="spinner-border text-success mb-3" role="status"></div>
            <h3>正在检索</h3>
        </div>
    `);

    $.ajax({
        url: '/api/qa/search',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ keyword, searchType, matchMode })
    }).done(function(res) {
        if (res.code === 200) {
            renderSearchResults(res.data);
        } else {
            renderSearchEmpty(res.msg || '未找到结果');
        }
    }).fail(function(err) {
        renderSearchEmpty(getErrorMessage(err, '查询失败'));
    });
}

function renderSearchResults(items) {
    const html = items.map(function(item) {
        return `
            <article class="search-result-item">
                <div>
                    <h3>${escapeHtml(item.name)}</h3>
                    <div class="badge-row">
                        <span class="tag">${escapeHtml(item.type)}</span>
                        ${item.image_url ? '<span class="tag">有图片</span>' : ''}
                    </div>
                </div>
                <div class="d-flex gap-2">
                    <button class="secondary-action" onclick='showKnowledgeCard(${JSON.stringify(item.name)})'>
                        <i class="fas fa-file-lines"></i>详情
                    </button>
                    <button class="secondary-action" onclick='showGraphByNode(${JSON.stringify(item.name)})'>
                        <i class="fas fa-project-diagram"></i>图谱
                    </button>
                </div>
            </article>
        `;
    }).join('');
    $('#search-result-box').removeClass('empty-state').html(html);
}

function renderSearchEmpty(message) {
    $('#search-result-box').addClass('empty-state').html(`
        <i class="fas fa-search"></i>
        <h3>没有匹配结果</h3>
        <p>${escapeHtml(message)}</p>
    `);
}

function showQADetail(name) {
    showKnowledgeCard(name);
}

function setKnowledgeCardImage(imageUrl, placeholderText) {
    const mediaEl = $('#knowledge-card-media');
    const imageEl = $('#knowledge-card-img');
    const placeholderEl = $('#knowledge-card-placeholder');

    if (imageUrl) {
        mediaEl.addClass('has-image');
        placeholderEl.text('');
        imageEl
            .off('error.kc')
            .on('error.kc', function() {
                mediaEl.removeClass('has-image');
                $(this).removeAttr('src');
                placeholderEl.text(placeholderText || '图片加载失败');
            })
            .attr('src', imageUrl);
    } else {
        mediaEl.removeClass('has-image');
        imageEl.removeAttr('src').off('error.kc');
        placeholderEl.text(placeholderText || '暂无图片');
    }
}

function autoSizeTextarea(el, maxHeight) {
    if (!el) return;
    el.style.height = 'auto';
    const cap = typeof maxHeight === 'number' ? maxHeight : 240;
    el.style.height = Math.min(el.scrollHeight, cap) + 'px';
}

function showKnowledgeCard(name) {
    const modalEl = document.getElementById('knowledgeCardModal');
    if (!modalEl) return;

    $('#knowledge-card-title').text(name);
    $('#knowledge-card-type').text('知识点');
    $('#knowledge-card-desc').text('正在加载详细介绍...');
    $('#knowledge-card-source').text('');
    setKnowledgeCardImage('', '图片加载中');

    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();

    $.get(`/api/entity/detail/${encodeURIComponent(name)}`)
        .done(function(res) {
            if (res.code !== 200) {
                $('#knowledge-card-desc').text(res.msg || '暂无详细介绍。');
                return;
            }
            const item = res.data;
            $('#knowledge-card-title').text(item.name || name);
            $('#knowledge-card-type').text(item.type || '知识点');
            $('#knowledge-card-desc').text(item.description || '暂无详细介绍。');
            setKnowledgeCardImage(item.image_url || '', item.type === '中药' ? '暂无核验图片' : '暂无图片');

            const sourceParts = [];
            if (item.source) sourceParts.push(`资料来源：${item.source}`);
            if (item.image_page) sourceParts.push(`图片：${item.image_page}`);
            if (item.image_source) sourceParts.push(`图片地址：${item.image_source}`);
            if (!item.image_url && item.type === '中药') sourceParts.push('该中药暂无核验图片，已避免显示不匹配照片。');
            $('#knowledge-card-source').text(sourceParts.join('  |  '));
        })
        .fail(function(err) {
            $('#knowledge-card-desc').text(getErrorMessage(err, '加载详情失败'));
        });
}

function showGraphByNode(nodeName) {
    showModule('module-kg');
    focusGraphNodeWhenReady(nodeName, 0);
}

function focusGraphNodeWhenReady(nodeName, attempt) {
    const input = document.getElementById('diseaseInput');
    if (input && typeof filterGraph === 'function') {
        input.value = nodeName;
        filterGraph(1);
        return;
    }
    if (attempt < 20) {
        setTimeout(function() {
            focusGraphNodeWhenReady(nodeName, attempt + 1);
        }, 150);
    }
}

function showGraphBySyndrome(syndromeName) {
    showGraphByNode(syndromeName);
}

function loadCollections() {
    $('#collection-list-box').addClass('empty-state').html(`
        <div class="spinner-border text-success mb-3" role="status"></div>
        <h3>正在加载</h3>
    `);

    $.get('/api/collection/list')
        .done(function(res) {
            if (res.code === 200 && res.data.length > 0) {
                renderCollections(res.data);
            } else {
                renderCollectionEmpty();
            }
        })
        .fail(function(err) {
            $('#collection-list-box').addClass('empty-state').html(`
                <i class="fas fa-circle-exclamation"></i>
                <h3>加载失败</h3>
                <p>${escapeHtml(getErrorMessage(err, '加载失败'))}</p>
            `);
        });
}

function renderCollections(items) {
    const html = items.map(function(item) {
        return `
            <article class="collection-card">
                <h3>收藏 #${escapeHtml(item.id)} · ${escapeHtml(formatDate(item.created_at))}</h3>
                <div class="summary-grid">
                    <div class="summary-block full">
                        <h4>用户描述</h4>
                        <p>${escapeHtml(item.user_description)}</p>
                    </div>
                    <div class="summary-block">
                        <h4>推理结果</h4>
                        <p>${escapeHtml(item.reasoning_result)}</p>
                    </div>
                    <div class="summary-block">
                        <h4>用药建议</h4>
                        <p>${escapeHtml(item.medication_advice)}</p>
                    </div>
                    <div class="summary-block full">
                        <h4>生活建议</h4>
                        <p>${escapeHtml(item.lifestyle_advice)}</p>
                    </div>
                </div>
                <div class="collection-actions">
                    <button class="secondary-action" onclick='showGraphByNode(${JSON.stringify(extractGraphKeyword(item))})'>
                        <i class="fas fa-project-diagram"></i>关联图谱
                    </button>
                    <button class="secondary-action delete-collection-btn" data-id="${escapeHtml(item.id)}">
                        <i class="fas fa-trash"></i>删除
                    </button>
                </div>
            </article>
        `;
    }).join('');
    $('#collection-list-box').removeClass('empty-state').html(html);
}

function renderCollectionEmpty() {
    $('#collection-list-box').addClass('empty-state').html(`
        <i class="fas fa-inbox"></i>
        <h3>暂无收藏</h3>
    `);
}

function addCollection(sessionId) {
    if (!sessionId) {
        alert('当前结果缺少问答记录编号，无法收藏。');
        return;
    }
    $.ajax({
        url: '/api/collection/add',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ sessionId })
    }).done(function(res) {
        if (res.code === 200) {
            alert('收藏成功。');
            loadStats();
        } else {
            alert(res.msg || '收藏失败');
        }
    }).fail(function(err) {
        alert(getErrorMessage(err, '收藏失败'));
    });
}

function deleteCollection(favoriteId) {
    if (!confirm('确认删除这条收藏？')) return;
    $.ajax({
        url: `/api/collection/delete/${favoriteId}`,
        method: 'DELETE'
    }).done(function(res) {
        if (res.code === 200) {
            loadCollections();
            loadStats();
        } else {
            alert(res.msg || '删除失败');
        }
    }).fail(function(err) {
        alert(getErrorMessage(err, '删除失败'));
    });
}

function extractGraphKeyword(item) {
    const text = [item.reasoning_result, item.medication_advice].join(' ');
    const match = text.match(/「([^」]+)」/);
    return match ? match[1] : (item.summary && item.summary.syndrome) || item.user_description || '';
}

function formatTags(items) {
    return (items || []).map(function(item) {
        return `<span class="tag">${escapeHtml(item)}</span>`;
    }).join('');
}

function getErrorMessage(err, fallback) {
    return (err.responseJSON && err.responseJSON.msg) || fallback;
}

function escapeHtml(value) {
    return String(value == null ? '' : value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function formatDate(value) {
    if (!value) return '';
    return value.replace('T', ' ');
}

function formatTime(value) {
    if (!value) return '';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
}
