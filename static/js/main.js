let lastAgentResult = null;
let qaConversationHistory = [];
let qaDialogueHistory = [];
let activeQAMode = 'auto';
const QA_CONTEXT_TOKEN_LIMIT = 200000;
const QA_DIALOGUE_STORAGE_KEY = 'tcm-gyn-qa-dialogue-v1';
const AUTH_TOKEN_KEY = 'tcm-gyn-auth-token';
let authMode = 'login';
let currentUser = null;
let manageChains = [];
let selectedChainIds = new Set();
let manageEntities = {};
let wizardState = createEmptyWizardState();
let wizardStep = 0;
let inlineCardEntity = null;
let activeCardEditorEntity = null;
let manageSearchTimers = {};

const WIZARD_STEPS = [
    { key: 'disease', type: 'disease', label: '疾病', multiple: false, placeholder: '输入疾病名称' },
    { key: 'syndrome', type: 'syndrome', label: '证型', multiple: false, placeholder: '输入证型名称' },
    { key: 'symptoms', type: 'symptom', searchTypes: ['symptom', 'tongue_pulse'], label: '症状/舌脉', multiple: true, placeholder: '输入症状或舌脉后按 Enter 添加' },
    { key: 'treatment', type: 'treatment', label: '治法', multiple: false, placeholder: '输入治法' },
    { key: 'formula', type: 'formula', label: '方剂', multiple: false, placeholder: '输入方剂' },
    { key: 'herbs', type: 'herb', label: '中药', multiple: true, placeholder: '输入中药后按 Enter 添加' }
];

const MANAGE_ENTITY_TYPES = [
    { type: 'disease', label: '疾病', icon: 'fa-virus' },
    { type: 'syndrome', label: '证型', icon: 'fa-diagram-project' },
    { type: 'symptom', label: '症状', icon: 'fa-notes-medical' },
    { type: 'tongue_pulse', label: '舌脉', icon: 'fa-wave-square' },
    { type: 'treatment', label: '治法', icon: 'fa-hand-holding-medical' },
    { type: 'formula', label: '方剂', icon: 'fa-prescription-bottle-medical' },
    { type: 'herb', label: '中药', icon: 'fa-seedling' }
];

$(document).ready(function() {
    setupAuthAjax();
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
    $('#logout-btn').on('click', logout);
    $('#auth-login-tab').on('click', function() { switchAuthMode('login'); });
    $('#auth-register-tab').on('click', function() { switchAuthMode('register'); });
    $('#auth-form').on('submit', submitAuthForm);
    $('#refresh-manage-btn').on('click', loadManageData);
    $('#chain-search-input').on('input', renderChainTable);
    $('#bulk-delete-chains-btn').on('click', bulkDeleteChains);
    $('#wizard-prev-btn').on('click', previousWizardStep);
    $('#wizard-next-btn').on('click', nextWizardStep);
    $('.manage-tabs .mode-switch-btn').on('click', function() {
        switchManagePanel($(this).data('panel'));
    });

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

    $(document).on('change', '#select-all-chains', function() {
        const checked = $(this).is(':checked');
        selectedChainIds = new Set(checked ? getFilteredChains().map(item => String(item.id)) : []);
        renderChainTable();
    });

    $(document).on('change', '.chain-select', function() {
        const id = String($(this).data('id'));
        if ($(this).is(':checked')) selectedChainIds.add(id);
        else selectedChainIds.delete(id);
        updateBulkDeleteState();
    });

    $(document).on('click', '.edit-chain-btn', function() {
        editChain($(this).data('id'));
    });

    $(document).on('click', '.delete-chain-btn', function() {
        deleteChain($(this).data('id'));
    });

    $(document).on('click', '.edit-card-btn', function() {
        openEntityCardEditor({
            type: $(this).data('type'),
            id: $(this).data('id'),
            name: $(this).data('name')
        }, 'manage');
    });

    $(document).on('click', '.entity-card-save', function() {
        saveCardFromEditor($(this).closest('.entity-card-editor'));
    });

    $(document).on('click', '.entity-card-cancel', function() {
        const editor = $(this).closest('.entity-card-editor');
        closeCardEditorModal(editor.data('scope'));
    });

    $(document).on('hidden.bs.modal', '#entityCardEditorModal', function() {
        const editor = $(this).find('.entity-card-editor');
        if (editor.data('scope') === 'wizard') {
            inlineCardEntity = null;
            focusCurrentWizardInput();
        }
        activeCardEditorEntity = null;
        $('#entity-card-editor-body').empty();
    });

    $(document).on('click', '.entity-card-remove-image', function() {
        const editor = $(this).closest('.entity-card-editor');
        editor.find('.card-remove-flag').val('1');
        editor.find('.card-image-preview').html('<div class="image-empty">图片将在保存后删除</div>');
    });

    $(document).on('change', '.entity-card-image-input', function() {
        previewCardImage(this);
    });

    $(document).on('input', '.wizard-single-input', function() {
        const step = currentWizardStep();
        wizardState[step.key] = $(this).val();
        wizardState.entities[step.key] = null;
        inlineCardEntity = null;
        updateWizardNavButtons();
        runWizardAutocomplete($(this), step, $(this).val());
    });

    $(document).on('blur', '.wizard-single-input', function() {
        const step = currentWizardStep();
        const value = $(this).val().trim();
        if (value) {
            setTimeout(function() {
                ensureWizardEntity(step, value, null, true);
            }, 140);
        }
    });

    $(document).on('input', '.wizard-tag-input', function() {
        runWizardAutocomplete($(this), currentWizardStep(), $(this).val());
    });

    $(document).on('keydown', '.wizard-tag-input', function(e) {
        if (e.key === 'Enter' && !e.isComposing) {
            e.preventDefault();
            addWizardTagFromInput($(this));
        }
    });

    $(document).on('click', '.wizard-add-tag-btn', function() {
        addWizardTagFromInput($(this).closest('.wizard-field').find('.wizard-tag-input'));
    });

    $(document).on('mousedown', '.wizard-suggest-option', function(e) {
        e.preventDefault();
        selectWizardSuggestion($(this));
    });

    $(document).on('click', '.wizard-tag-remove', function() {
        const step = currentWizardStep();
        removeWizardTag(step, $(this).data('name'));
    });

    $(document).on('click', '.wizard-edit-card-btn', function() {
        openWizardCardEditor($(this).data('type'), $(this).data('name'), $(this).data('id'));
    });

    $(document).on('click', '#wizard-confirm-submit', submitWizardChain);
    $(document).on('click', '#wizard-back-edit', function() {
        wizardStep = WIZARD_STEPS.length - 1;
        renderWizardStep();
    });
    $(document).on('click', '#wizard-reset-btn', function() {
        resetWizard();
        showToast('已重置表单');
    });

    restoreQADialogue();
    hydrateSession();
});

function setupAuthAjax() {
    $.ajaxSetup({
        beforeSend: function(xhr) {
            const token = getAuthToken();
            if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);
        }
    });
    $(document).ajaxError(function(_event, xhr, settings) {
        if (xhr.status !== 401) return;
        const url = String(settings && settings.url ? settings.url : '');
        if (url.startsWith('/api/auth/login') || url.startsWith('/api/auth/register')) return;
        const message = (xhr.responseJSON && (xhr.responseJSON.message || xhr.responseJSON.msg)) || '请先登录后继续使用。';
        showAuthScreen(message);
    });
}

function getAuthToken() {
    return localStorage.getItem(AUTH_TOKEN_KEY) || '';
}

function setAuthToken(token) {
    if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
    else localStorage.removeItem(AUTH_TOKEN_KEY);
}

function hydrateSession() {
    const token = getAuthToken();
    if (!token) {
        showAuthScreen();
        return;
    }
    $.get('/api/auth/me')
        .done(function(res) {
            if (res.code === 200 && res.data) {
                currentUser = res.data;
                showAppShell();
                initializeProtectedData();
            } else {
                showAuthScreen('登录状态已过期，请重新登录。');
            }
        })
        .fail(function() {
            showAuthScreen('登录状态已过期，请重新登录。');
        });
}

function initializeProtectedData() {
    loadStats();
    loadLLMDefaults();
    loadQAOptions();
    loadRecommendations();
}

function showAuthScreen(message) {
    setAuthToken('');
    currentUser = null;
    $('#wrapper').hide();
    $('#auth-screen').show();
    if (message) {
        $('#auth-message').text(message).addClass('error').removeClass('success');
    }
}

function showAppShell() {
    $('#auth-screen').hide();
    $('#wrapper').show();
    $('#current-username').text(currentUser ? currentUser.username : '已登录');
    $('#auth-message').text('').removeClass('error success');
}

function switchAuthMode(mode) {
    authMode = mode === 'register' ? 'register' : 'login';
    $('#auth-login-tab, #auth-register-tab').removeClass('active');
    $(`#auth-${authMode}-tab`).addClass('active');
    $('#auth-submit-btn').html(authMode === 'register'
        ? '<i class="fas fa-user-plus"></i>注册'
        : '<i class="fas fa-right-to-bracket"></i>登录');
    $('#auth-message').text('').removeClass('error success');
}

function submitAuthForm(e) {
    e.preventDefault();
    const username = $('#auth-username').val().trim();
    const password = $('#auth-password').val();
    if (!username) {
        $('#auth-message').text('请输入用户名。').addClass('error');
        $('#auth-username').focus();
        return;
    }
    if (!password) {
        $('#auth-message').text('请输入密码。').addClass('error');
        $('#auth-password').focus();
        return;
    }
    const submit = $('#auth-submit-btn');
    submit.prop('disabled', true).html('<i class="fas fa-spinner fa-spin"></i>处理中');
    $.ajax({
        url: authMode === 'register' ? '/api/auth/register' : '/api/auth/login',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ username, password })
    }).done(function(res) {
        if (res.code === 200 && res.data && res.data.token) {
            setAuthToken(res.data.token);
            currentUser = res.data.user;
            showAppShell();
            initializeProtectedData();
            showToast(authMode === 'register' ? '注册成功' : '登录成功');
        } else {
            $('#auth-message').text(res.message || res.msg || '操作失败').addClass('error');
        }
    }).fail(function(err) {
        $('#auth-message').text(getErrorMessage(err, '操作失败')).addClass('error');
    }).always(function() {
        submit.prop('disabled', false).html(authMode === 'register'
            ? '<i class="fas fa-user-plus"></i>注册'
            : '<i class="fas fa-right-to-bracket"></i>登录');
    });
}

function logout() {
    $.ajax({ url: '/api/auth/logout', method: 'POST' }).always(function() {
        setAuthToken('');
        showAuthScreen('已退出登录。');
    });
}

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
    if (targetId === 'module-manage') {
        loadManageData();
        renderWizardStep();
    }
    if (targetId === 'module-help') {
        renderHelpModule();
    }
}

function showModule(targetId) {
    activateModule(targetId);
}

function createEmptyWizardState() {
    return {
        editingId: null,
        disease: '',
        syndrome: '',
        symptoms: [],
        treatment: '',
        formula: '',
        herbs: [],
        entities: {
            disease: null,
            syndrome: null,
            symptoms: {},
            treatment: null,
            formula: null,
            herbs: {}
        }
    };
}

function switchManagePanel(panelId) {
    const target = panelId || 'manage-panel-wizard';
    $('.manage-tabs .mode-switch-btn').removeClass('active');
    $(`.manage-tabs .mode-switch-btn[data-panel="${target}"]`).addClass('active');
    $('.manage-panel').hide();
    $('#' + target).show();
    if (target === 'manage-panel-chains') {
        loadManageData();
    } else {
        renderWizardStep();
    }
}

function loadManageData() {
    $('#chain-table-box').html('<div class="empty-state"><div class="spinner-border text-success mb-3"></div><h3>正在加载</h3></div>');
    const chainPromise = $.get('/api/manage/chains').then(function(res) {
        manageChains = res.code === 200 ? (res.data || []) : [];
    });
    const entityPromises = MANAGE_ENTITY_TYPES.map(function(item) {
        return $.get('/api/manage/entities', { type: item.type }).then(function(res) {
            manageEntities[item.type] = res.code === 200 ? (res.data || []) : [];
        });
    });
    return Promise.all([chainPromise].concat(entityPromises))
        .then(function() {
            selectedChainIds = new Set([...selectedChainIds].filter(function(id) {
                return manageChains.some(function(item) { return String(item.id) === String(id); });
            }));
            renderChainTable();
            renderEntityGroups();
        })
        .catch(function(err) {
            $('#chain-table-box').html(`
                <div class="empty-state">
                    <i class="fas fa-circle-exclamation"></i>
                    <h3>加载失败</h3>
                    <p>${escapeHtml(getErrorMessage(err, '管理数据加载失败'))}</p>
                </div>
            `);
        });
}

function getFilteredChains() {
    const keyword = ($('#chain-search-input').val() || '').trim().toLowerCase();
    if (!keyword) return manageChains;
    return manageChains.filter(function(item) {
        const text = [
            item.disease,
            item.syndrome,
            item.formula,
            item.treatment,
            (item.symptoms || []).join('、'),
            (item.herbs || []).join('、')
        ].join(' ').toLowerCase();
        return text.includes(keyword);
    });
}

function renderChainTable() {
    const rows = getFilteredChains();
    updateBulkDeleteState();
    if (!rows.length) {
        $('#chain-table-box').html(`
            <div class="empty-state">
                <i class="fas fa-table-list"></i>
                <h3>暂无诊疗关系链</h3>
                <p>可以切换到“添加/编辑诊疗关系链”录入新数据。</p>
            </div>
        `);
        return;
    }
    const allChecked = rows.every(function(item) { return selectedChainIds.has(String(item.id)); });
    const body = rows.map(function(item) {
        const herbs = item.herbs || [];
        const herbText = herbs.slice(0, 3).join('、') + (herbs.length > 3 ? ` +${herbs.length - 3} more` : '');
        const diseaseEntity = item.entities && item.entities.disease ? item.entities.disease : null;
        const cardButton = diseaseEntity
            ? `<button type="button" class="secondary-action small-action edit-card-btn" data-type="${escapeHtml(diseaseEntity.api_type || 'disease')}" data-id="${escapeHtml(diseaseEntity.id)}" data-name="${escapeHtml(diseaseEntity.name)}"><i class="fas fa-id-card"></i>编辑名片</button>`
            : '';
        return `
            <tr>
                <td><input type="checkbox" class="chain-select" data-id="${escapeHtml(item.id)}" ${selectedChainIds.has(String(item.id)) ? 'checked' : ''}></td>
                <td><strong>${escapeHtml(item.disease)}</strong></td>
                <td>${escapeHtml(item.syndrome)}</td>
                <td>${escapeHtml(item.formula || '-')}</td>
                <td>${escapeHtml(herbText || '-')}</td>
                <td>
                    <div class="table-actions">
                        <button type="button" class="secondary-action small-action edit-chain-btn" data-id="${escapeHtml(item.id)}"><i class="fas fa-pen"></i>编辑</button>
                        ${cardButton}
                        <button type="button" class="secondary-action small-action danger-action delete-chain-btn" data-id="${escapeHtml(item.id)}"><i class="fas fa-trash"></i>删除</button>
                    </div>
                </td>
            </tr>
        `;
    }).join('');
    $('#chain-table-box').html(`
        <table class="manage-table">
            <thead>
                <tr>
                    <th><input type="checkbox" id="select-all-chains" ${allChecked ? 'checked' : ''}></th>
                    <th>疾病</th>
                    <th>证型</th>
                    <th>方剂</th>
                    <th>中药</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>${body}</tbody>
        </table>
    `);
    updateBulkDeleteState();
}

function updateBulkDeleteState() {
    const count = selectedChainIds.size;
    $('#bulk-delete-chains-btn')
        .toggle(count > 0)
        .html(`<i class="fas fa-trash"></i>批量删除${count ? `（${count}）` : ''}`);
}

function editChain(chainId) {
    const chain = manageChains.find(function(item) { return String(item.id) === String(chainId); });
    if (!chain) {
        showToast('未找到要编辑的诊疗链', 'error');
        return;
    }
    wizardState = createEmptyWizardState();
    wizardState.editingId = chain.id;
    wizardState.disease = chain.disease || '';
    wizardState.syndrome = chain.syndrome || '';
    wizardState.symptoms = (chain.symptoms || []).slice();
    wizardState.treatment = chain.treatment || '';
    wizardState.formula = chain.formula || '';
    wizardState.herbs = (chain.herbs || []).slice();
    if (chain.entities) {
        wizardState.entities.disease = chain.entities.disease || null;
        wizardState.entities.syndrome = chain.entities.syndrome || null;
        wizardState.entities.treatment = chain.entities.treatment || null;
        wizardState.entities.formula = chain.entities.formula || null;
    }
    wizardStep = 0;
    switchManagePanel('manage-panel-wizard');
}

function deleteChain(chainId) {
    if (!confirm('确认删除这条诊疗关系链？')) return;
    $.ajax({
        url: `/api/manage/chain/${encodeURIComponent(chainId)}`,
        method: 'DELETE'
    }).done(function(res) {
        if (res.code === 200) {
            selectedChainIds.delete(String(chainId));
            showToast('删除成功');
            loadManageData();
            refreshKnowledgeGraph();
        } else {
            showToast(res.message || res.msg || '删除失败', 'error');
        }
    }).fail(function(err) {
        showToast(getErrorMessage(err, '删除失败'), 'error');
    });
}

function bulkDeleteChains() {
    const ids = [...selectedChainIds];
    if (!ids.length) return;
    if (!confirm(`确认删除选中的 ${ids.length} 条诊疗关系链？`)) return;
    Promise.all(ids.map(function(id) {
        return $.ajax({ url: `/api/manage/chain/${encodeURIComponent(id)}`, method: 'DELETE' });
    })).then(function() {
        selectedChainIds.clear();
        showToast('批量删除成功');
        loadManageData();
        refreshKnowledgeGraph();
    }).catch(function(err) {
        showToast(getErrorMessage(err, '批量删除失败'), 'error');
        loadManageData();
    });
}

function renderEntityGroups() {
    const groups = MANAGE_ENTITY_TYPES.map(function(config) {
        const entities = manageEntities[config.type] || [];
        const list = entities.map(function(entity) {
            const badges = [
                entity.has_description ? '<span class="mini-badge">有简介</span>' : '',
                entity.has_image ? '<span class="mini-badge">有图片</span>' : ''
            ].join('');
            return `
                <div class="entity-pill">
                    <span>${escapeHtml(entity.name)}</span>
                    <div class="entity-pill-meta">${badges}</div>
                    <button type="button" class="secondary-action small-action edit-card-btn" data-type="${escapeHtml(config.type)}" data-id="${escapeHtml(entity.id)}" data-name="${escapeHtml(entity.name)}">
                        <i class="fas fa-id-card"></i>编辑名片
                    </button>
                </div>
            `;
        }).join('') || '<div class="entity-empty">暂无实体</div>';
        return `
            <div class="entity-group">
                <div class="entity-group-title">
                    <span><i class="fas ${config.icon}"></i>${escapeHtml(config.label)}</span>
                    <small>${entities.length} 个</small>
                </div>
                <div class="entity-pill-list">${list}</div>
            </div>
        `;
    }).join('');
    $('#entity-groups-box').html(`<div class="entity-group-grid">${groups}</div>`);
}

function openEntityCardEditor(entity, scope, silent) {
    if (!entity || !entity.id || !entity.type) {
        showToast('实体信息不完整，无法编辑名片', 'error');
        return;
    }
    if (scope === 'manage') activeCardEditorEntity = entity;
    const modalEl = document.getElementById('entityCardEditorModal');
    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    $('#entity-card-editor-body').html('<div class="entity-card-editor loading"><div class="spinner-border text-success"></div><span>正在加载名片</span></div>');
    modal.show();
    $.get(`/api/manage/entity/${encodeURIComponent(entity.type)}/${encodeURIComponent(entity.id)}/card`)
        .done(function(res) {
            if (res.code === 200 && res.data) {
                $('#entity-card-editor-body').html(renderCardEditor(res.data, scope));
            } else {
                $('#entity-card-editor-body').empty();
                showToast(res.message || res.msg || '名片加载失败', 'error');
                closeCardEditorModal(scope);
            }
        })
        .fail(function(err) {
            $('#entity-card-editor-body').empty();
            showToast(getErrorMessage(err, '名片加载失败'), 'error');
            closeCardEditorModal(scope);
        });
}

function closeCardEditorModal(scope) {
    const modalEl = document.getElementById('entityCardEditorModal');
    if (modalEl) {
        bootstrap.Modal.getOrCreateInstance(modalEl).hide();
    }
    if (scope === 'wizard') {
        inlineCardEntity = null;
        focusCurrentWizardInput();
    }
}

function renderCardEditor(entity, scope) {
    const image = entity.image_url
        ? `<img src="${escapeHtml(entity.image_url)}" alt="${escapeHtml(entity.name)}">`
        : '<div class="image-empty">暂无图片</div>';
    return `
        <div class="entity-card-editor" data-scope="${escapeHtml(scope)}" data-type="${escapeHtml(entity.api_type || entity.type)}" data-id="${escapeHtml(entity.id)}" data-name="${escapeHtml(entity.name)}">
            <div class="detail-head">
                <h3>知识实体名片编辑</h3>
                <button type="button" class="secondary-action small-action entity-card-cancel"><i class="fas fa-xmark"></i>关闭</button>
            </div>
            <div class="card-editor-grid">
                <div class="card-editor-main">
                    <label class="field-label">名称</label>
                    <input type="text" class="form-control" value="${escapeHtml(entity.name)}" readonly>
                    <label class="field-label mt-3">简介</label>
                    <textarea class="form-control entity-card-description" rows="7" placeholder="请输入该实体的简介">${escapeHtml(entity.description || '')}</textarea>
                    <div class="card-editor-actions">
                        <button type="button" class="primary-action entity-card-save"><i class="fas fa-floppy-disk"></i>保存名片</button>
                        <button type="button" class="secondary-action entity-card-cancel">取消</button>
                    </div>
                </div>
                <div class="card-editor-media">
                    <label class="field-label">图片</label>
                    <div class="card-image-preview">${image}</div>
                    <input type="hidden" class="card-remove-flag" value="0">
                    <label class="secondary-action small-action upload-button">
                        <i class="fas fa-upload"></i>上传图片
                        <input type="file" class="entity-card-image-input" accept="image/jpeg,image/png,image/webp">
                    </label>
                    <button type="button" class="secondary-action small-action danger-action entity-card-remove-image">
                        <i class="fas fa-image-slash"></i>删除图片
                    </button>
                    <p class="image-hint">支持 jpg / png / webp，最大 2MB。</p>
                </div>
            </div>
        </div>
    `;
}

function previewCardImage(input) {
    const file = input.files && input.files[0];
    const editor = $(input).closest('.entity-card-editor');
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
        showToast('图片不能超过 2MB', 'error');
        input.value = '';
        return;
    }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
        showToast('仅支持 jpg、png、webp 图片', 'error');
        input.value = '';
        return;
    }
    editor.find('.card-remove-flag').val('0');
    const url = URL.createObjectURL(file);
    editor.find('.card-image-preview').html(`<img src="${url}" alt="图片预览">`);
}

function saveCardFromEditor(editor) {
    if (!editor || !editor.length) return;
    const type = editor.data('type');
    const id = editor.data('id');
    const scope = editor.data('scope');
    const fileInput = editor.find('.entity-card-image-input')[0];
    const file = fileInput && fileInput.files ? fileInput.files[0] : null;
    if (file && file.size > 2 * 1024 * 1024) {
        showToast('图片不能超过 2MB', 'error');
        return;
    }
    const formData = new FormData();
    formData.append('description', editor.find('.entity-card-description').val() || '');
    if (editor.find('.card-remove-flag').val() === '1') formData.append('remove_image', '1');
    if (file) formData.append('image', file);

    const btn = editor.find('.entity-card-save');
    btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin"></i>保存中');
    $.ajax({
        url: `/api/manage/entity/${encodeURIComponent(type)}/${encodeURIComponent(id)}/card`,
        method: 'PUT',
        data: formData,
        processData: false,
        contentType: false
    }).done(function(res) {
        if (res.code === 200 && res.data) {
            showToast('保存成功');
            syncWizardEntity(res.data);
            refreshKnowledgeGraph();
            if (scope === 'wizard') {
                inlineCardEntity = null;
                closeCardEditorModal(scope);
                focusCurrentWizardInput();
            } else {
                activeCardEditorEntity = null;
                closeCardEditorModal(scope);
                loadManageData();
            }
        } else {
            showToast(res.message || res.msg || '保存失败', 'error');
        }
    }).fail(function(err) {
        showToast(getErrorMessage(err, '保存失败'), 'error');
    }).always(function() {
        btn.prop('disabled', false).html('<i class="fas fa-floppy-disk"></i>保存名片');
    });
}

function currentWizardStep() {
    return WIZARD_STEPS[Math.min(wizardStep, WIZARD_STEPS.length - 1)];
}

function renderWizardStep() {
    if (!$('#wizard-step-box').length) return;
    if (wizardStep >= WIZARD_STEPS.length) {
        renderWizardPreview();
        return;
    }
    const step = currentWizardStep();
    $('#wizard-step-box').show();
    $('#wizard-preview-box').hide().empty();
    $('.wizard-actions').show();
    $('#wizard-progress-text').text(`第 ${wizardStep + 1} 步 / 共 6 步`);
    $('#wizard-context-text').text(buildWizardContext(step));
    $('#wizard-progress-fill').css('width', `${((wizardStep + 1) / WIZARD_STEPS.length) * 100}%`);
    const fieldHtml = step.multiple ? renderWizardMultiField(step) : renderWizardSingleField(step);
    $('#wizard-step-box').html(fieldHtml);
    updateWizardNavButtons();
}

function buildWizardContext(step) {
    if (step.key === 'syndrome' && wizardState.disease) return `当前疾病：${wizardState.disease}`;
    if (wizardState.editingId) return `正在编辑诊疗链 #${wizardState.editingId}`;
    return '';
}

function renderWizardSingleField(step) {
    const value = wizardState[step.key] || '';
    const entity = wizardState.entities[step.key];
    const editButton = value ? `
        <button type="button" class="link-button wizard-edit-card-btn" data-type="${escapeHtml(step.type)}" data-id="${escapeHtml(entity ? entity.id : '')}" data-name="${escapeHtml(value)}">
            <i class="fas fa-id-card"></i>编辑此实体名片
        </button>
    ` : '';
    return `
        <div class="wizard-field" data-key="${escapeHtml(step.key)}">
            <label class="field-label">${escapeHtml(step.label)}</label>
            <input type="text" class="form-control wizard-single-input" value="${escapeHtml(value)}" placeholder="${escapeHtml(step.placeholder)}" autocomplete="off">
            <div class="wizard-suggest-list"></div>
            <div class="wizard-inline-tools">${editButton}</div>
            <div class="wizard-validation-msg"></div>
        </div>
    `;
}

function renderWizardMultiField(step) {
    const tags = wizardState[step.key] || [];
    const chips = tags.map(function(tag) {
        const entity = wizardState.entities[step.key][tag];
        const tagType = entity ? (entity.api_type || entity.type || step.type) : inferWizardEntityType(step, tag);
        return `
            <span class="tag-chip">
                ${escapeHtml(tag)}
                <button type="button" class="wizard-edit-card-btn chip-icon" title="编辑名片" data-type="${escapeHtml(tagType)}" data-id="${escapeHtml(entity ? entity.id : '')}" data-name="${escapeHtml(tag)}"><i class="fas fa-id-card"></i></button>
                <button type="button" class="wizard-tag-remove chip-icon" title="移除" data-name="${escapeHtml(tag)}"><i class="fas fa-xmark"></i></button>
            </span>
        `;
    }).join('');
    return `
        <div class="wizard-field" data-key="${escapeHtml(step.key)}">
            <label class="field-label">${escapeHtml(step.label)}</label>
            <div class="tag-input-box">
                <div class="tag-chip-row">${chips}</div>
                <div class="tag-input-line">
                    <input type="text" class="form-control wizard-tag-input" placeholder="${escapeHtml(step.placeholder)}" autocomplete="off">
                    <button type="button" class="secondary-action wizard-add-tag-btn"><i class="fas fa-plus"></i>添加</button>
                </div>
            </div>
            <div class="wizard-suggest-list"></div>
            <div class="wizard-validation-msg"></div>
        </div>
    `;
}

function updateWizardNavButtons() {
    $('#wizard-prev-btn').prop('disabled', wizardStep <= 0);
    $('#wizard-next-btn')
        .prop('disabled', !validateWizardStep(wizardStep))
        .html(wizardStep === WIZARD_STEPS.length - 1 ? '<i class="fas fa-eye"></i>预览' : '下一步');
}

function validateWizardStep(index) {
    const step = WIZARD_STEPS[index];
    if (!step) return false;
    if (step.multiple) return (wizardState[step.key] || []).length > 0;
    return Boolean((wizardState[step.key] || '').trim());
}

function findFirstInvalidStep() {
    for (let i = 0; i < WIZARD_STEPS.length; i += 1) {
        if (!validateWizardStep(i)) return i;
    }
    return -1;
}

function previousWizardStep() {
    if (wizardStep >= WIZARD_STEPS.length) wizardStep = WIZARD_STEPS.length - 1;
    else wizardStep = Math.max(0, wizardStep - 1);
    renderWizardStep();
}

function nextWizardStep() {
    if (!validateWizardStep(wizardStep)) {
        $('.wizard-field').addClass('field-error');
        $('.wizard-validation-msg').text('请先补全当前步骤。');
        return;
    }
    const step = currentWizardStep();
    if (!step.multiple && wizardState[step.key]) {
        ensureWizardEntity(step, wizardState[step.key], null, false);
    }
    wizardStep += 1;
    renderWizardStep();
}

function runWizardAutocomplete(input, step, query) {
    const list = input.closest('.wizard-field').find('.wizard-suggest-list');
    const clean = (query || '').trim();
    clearTimeout(manageSearchTimers[step.key]);
    if (!clean) {
        list.empty().hide();
        return;
    }
    manageSearchTimers[step.key] = setTimeout(function() {
        const searchTypes = step.searchTypes || [step.type];
        Promise.all(searchTypes.map(function(type) {
            return $.get('/api/manage/search', { type, q: clean })
                .then(function(res) { return res.code === 200 ? (res.data || []) : []; })
                .catch(function() { return []; });
        })).then(function(resultGroups) {
            const seen = new Set();
            const items = [];
            resultGroups.flat().forEach(function(item) {
                const key = `${item.api_type || item.type}:${item.name}`;
                if (seen.has(key)) return;
                seen.add(key);
                items.push(item);
            });
            const html = items.map(function(item) {
                const itemType = item.api_type || inferWizardEntityType(step, item.name);
                const meta = [
                    item.type || entityTypeLabel(itemType),
                    item.has_description ? '有简介' : '',
                    item.has_image ? '有图片' : ''
                ].filter(Boolean).join(' / ');
                return `
                    <button type="button" class="wizard-suggest-option" data-id="${escapeHtml(item.id)}" data-name="${escapeHtml(item.name)}" data-type="${escapeHtml(itemType)}">
                        <span>${escapeHtml(item.name)}</span>
                        <small>${escapeHtml(meta || '已有实体')}</small>
                    </button>
                `;
            }).join('');
            const createType = inferWizardEntityType(step, clean);
            const createHtml = `
                <button type="button" class="wizard-suggest-option create-option" data-name="${escapeHtml(clean)}" data-type="${escapeHtml(createType)}">
                    <span>创建“${escapeHtml(clean)}”</span>
                    <small>${escapeHtml(entityTypeLabel(createType))}</small>
                </button>
            `;
            list.html(html + createHtml).show();
        });
    }, 220);
}

function selectWizardSuggestion(option) {
    const step = currentWizardStep();
    const entity = {
        id: option.data('id'),
        name: option.data('name'),
        api_type: option.data('type'),
        type: option.data('type')
    };
    if (step.multiple) {
        addWizardTag(step, entity.name, entity.id ? entity : null, entity.api_type);
    } else {
        wizardState[step.key] = entity.name;
        if (entity.id) {
            wizardState.entities[step.key] = entity;
            inlineCardEntity = entity;
            renderWizardStep();
        } else {
            ensureWizardEntity(step, entity.name, { api_type: entity.api_type }, true);
        }
    }
}

function addWizardTagFromInput(input) {
    const step = currentWizardStep();
    const value = (input.val() || '').trim();
    if (!value) return;
    addWizardTag(step, value, null, inferWizardEntityType(step, value));
}

function addWizardTag(step, name, entity, forcedType) {
    const clean = (name || '').trim();
    if (!clean) return;
    const tags = wizardState[step.key] || [];
    if (!tags.includes(clean)) tags.push(clean);
    wizardState[step.key] = tags;
    if (entity) wizardState.entities[step.key][clean] = entity;
    else ensureWizardEntity(step, clean, { api_type: forcedType || inferWizardEntityType(step, clean) }, false);
    renderWizardStep();
}

function removeWizardTag(step, name) {
    const clean = (name || '').trim();
    wizardState[step.key] = (wizardState[step.key] || []).filter(function(item) { return item !== clean; });
    delete wizardState.entities[step.key][clean];
    renderWizardStep();
}

function ensureWizardEntity(step, name, entity, rerender) {
    const clean = (name || '').trim();
    if (!clean) return Promise.resolve(null);
    if (entity && entity.id) {
        setWizardEntity(step, clean, entity);
        if (rerender) renderWizardStep();
        return Promise.resolve(entity);
    }
    const entityType = (entity && entity.api_type) || inferWizardEntityType(step, clean);
    return $.ajax({
        url: '/api/manage/entity/ensure',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({ type: entityType, name: clean })
    }).then(function(res) {
        if (res.code === 200 && res.data) {
            setWizardEntity(step, clean, res.data);
            if (rerender) renderWizardStep();
            return res.data;
        }
        throw new Error(res.message || res.msg || '实体准备失败');
    }).catch(function(err) {
        showToast(err.message || getErrorMessage(err, '实体准备失败'), 'error');
        return null;
    });
}

function setWizardEntity(step, name, entity) {
    if (step.multiple) {
        wizardState.entities[step.key][name] = entity;
    } else {
        wizardState.entities[step.key] = entity;
        inlineCardEntity = entity;
    }
}

function inferWizardEntityType(step, name) {
    if (step && step.key === 'symptoms' && /舌|脉|苔/.test(String(name || ''))) {
        return 'tongue_pulse';
    }
    return step ? step.type : 'symptom';
}

function entityTypeLabel(type) {
    const item = MANAGE_ENTITY_TYPES.find(function(config) { return config.type === type; });
    if (item) return item.label;
    if (type === 'tongue_pulse') return '舌脉';
    return type || '实体';
}

function openWizardCardEditor(type, name, id) {
    const clean = (name || '').trim();
    if (!clean) {
        showToast('请先输入实体名称', 'error');
        return;
    }
    const step = currentWizardStep();
    const open = function(entity) {
        inlineCardEntity = entity;
        openEntityCardEditor({ type: entity.api_type || type, id: entity.id, name: entity.name }, 'wizard');
    };
    if (id) {
        open({ api_type: type, id: id, name: clean });
        return;
    }
    ensureWizardEntity(step, clean, { api_type: type }, false).then(function(entity) {
        if (entity) open(entity);
    });
}

function syncWizardEntity(entity) {
    if (!entity) return;
    const entityType = entity.api_type || entity.type;
    WIZARD_STEPS.forEach(function(step) {
        const stepTypes = step.searchTypes || [step.type];
        if (!stepTypes.includes(entityType)) return;
        if (step.multiple && (wizardState[step.key] || []).includes(entity.name)) {
            wizardState.entities[step.key][entity.name] = entity;
        }
        if (!step.multiple && wizardState[step.key] === entity.name) {
            wizardState.entities[step.key] = entity;
        }
    });
}

function renderWizardPreview() {
    const invalid = findFirstInvalidStep();
    if (invalid >= 0) {
        wizardStep = invalid;
        renderWizardStep();
        $('.wizard-field').addClass('field-error');
        $('.wizard-validation-msg').text('请补全该步骤后再提交。');
        return;
    }
    $('#wizard-step-box').hide();
    $('.wizard-actions').hide();
    $('#wizard-progress-text').text('预览诊疗关系链');
    $('#wizard-context-text').text(wizardState.editingId ? `正在编辑诊疗链 #${wizardState.editingId}` : '');
    $('#wizard-progress-fill').css('width', '100%');
    const flow = [
        { label: '疾病', value: wizardState.disease },
        { label: '证型', value: wizardState.syndrome },
        { label: '症状/舌脉', value: wizardState.symptoms.join('、') },
        { label: '治法', value: wizardState.treatment },
        { label: '方剂', value: wizardState.formula },
        { label: '中药', value: wizardState.herbs.join('、') }
    ].map(function(item, index, arr) {
        return `
            <div class="preview-node">
                <small>${escapeHtml(item.label)}</small>
                <strong>${escapeHtml(item.value)}</strong>
            </div>
            ${index < arr.length - 1 ? '<div class="preview-arrow"><i class="fas fa-arrow-right"></i></div>' : ''}
        `;
    }).join('');
    $('#wizard-preview-box').show().html(`
        <div class="wizard-preview">
            <h3>提交前预览</h3>
            <div class="preview-flow">${flow}</div>
            <div class="wizard-preview-actions">
                <button type="button" class="secondary-action" id="wizard-back-edit"><i class="fas fa-arrow-left"></i>返回修改</button>
                <button type="button" class="primary-action" id="wizard-confirm-submit"><i class="fas fa-check"></i>确认提交</button>
                <button type="button" class="secondary-action" id="wizard-reset-btn"><i class="fas fa-rotate-left"></i>重置</button>
            </div>
        </div>
    `);
}

function submitWizardChain() {
    const invalid = findFirstInvalidStep();
    if (invalid >= 0) {
        wizardStep = invalid;
        renderWizardStep();
        $('.wizard-field').addClass('field-error');
        $('.wizard-validation-msg').text('请补全该步骤后再提交。');
        return;
    }
    const payload = {
        disease: wizardState.disease,
        syndrome: wizardState.syndrome,
        symptoms: wizardState.symptoms.filter(function(name) {
            const entity = wizardState.entities.symptoms[name];
            const type = entity ? (entity.api_type || entity.type) : inferWizardEntityType(WIZARD_STEPS[2], name);
            return type !== 'tongue_pulse';
        }),
        tongue_pulses: wizardState.symptoms.filter(function(name) {
            const entity = wizardState.entities.symptoms[name];
            const type = entity ? (entity.api_type || entity.type) : inferWizardEntityType(WIZARD_STEPS[2], name);
            return type === 'tongue_pulse';
        }),
        treatment: wizardState.treatment,
        formula: wizardState.formula,
        herbs: wizardState.herbs
    };
    const isEdit = Boolean(wizardState.editingId);
    const btn = $('#wizard-confirm-submit');
    btn.prop('disabled', true).html('<i class="fas fa-spinner fa-spin"></i>提交中');
    $.ajax({
        url: isEdit ? `/api/manage/chain/${encodeURIComponent(wizardState.editingId)}` : '/api/manage/chain',
        method: isEdit ? 'PUT' : 'POST',
        contentType: 'application/json',
        data: JSON.stringify(payload)
    }).done(function(res) {
        if (res.code === 200) {
            showToast(isEdit ? '保存成功' : '添加成功');
            resetWizard();
            loadManageData();
            refreshKnowledgeGraph();
        } else {
            showToast(res.message || res.msg || '提交失败', 'error');
        }
    }).fail(function(err) {
        showToast(getErrorMessage(err, '提交失败'), 'error');
    }).always(function() {
        btn.prop('disabled', false).html('<i class="fas fa-check"></i>确认提交');
    });
}

function resetWizard() {
    wizardState = createEmptyWizardState();
    wizardStep = 0;
    inlineCardEntity = null;
    renderWizardStep();
}

function focusCurrentWizardInput() {
    setTimeout(function() {
        const input = $('.wizard-single-input:visible, .wizard-tag-input:visible').first();
        if (input.length) input.trigger('focus');
    }, 60);
}

function refreshKnowledgeGraph() {
    loadStats();
    loadQAOptions();
    if ($('#module-kg').is(':visible') && typeof loadFullGraph === 'function') {
        loadFullGraph();
    }
}

function renderHelpModule() {
    if ($('#module-help .help-grid').length) return;
    $('#module-help-content').html(`
        <section class="panel help-intro">
            <h2>系统功能概览</h2>
            <p>本系统围绕中医妇科诊疗链构建个人知识图谱：疾病 → 证型 → 症状/舌脉 → 治法 → 方剂 → 中药。每位用户都有独立数据库副本，新增、编辑、删除和名片内容只影响当前账号。</p>
        </section>
        <div class="help-grid">
            <article class="help-card">
                <i class="fas fa-house"></i>
                <h3>工作台</h3>
                <p>查看诊疗样本、知识实体、三元组和收藏数量。需要重新导入当前个人库数据时，可点击右上角刷新按钮。</p>
            </article>
            <article class="help-card">
                <i class="fas fa-stethoscope"></i>
                <h3>智能问答</h3>
                <p>输入患者描述、症状和舌脉，可进行辨证推理；也可切换到知识检索，查询疾病、证型、方剂、中药等知识点。</p>
            </article>
            <article class="help-card">
                <i class="fas fa-project-diagram"></i>
                <h3>知识图谱</h3>
                <p>浏览诊疗链图谱，点击节点查看知识实体名片。可按节点名称筛选图谱并查看相关关系。</p>
            </article>
            <article class="help-card">
                <i class="fas fa-database"></i>
                <h3>管理数据库</h3>
                <p>通过六步向导添加或编辑诊疗关系链；在“管理现有数据”中搜索、编辑、删除或批量删除已有链条。</p>
            </article>
            <article class="help-card">
                <i class="fas fa-id-card"></i>
                <h3>实体名片</h3>
                <p>点击“编辑名片”可弹窗编辑名称对应的简介和图片。保存后图谱节点详情立即使用新的名片内容。</p>
            </article>
            <article class="help-card">
                <i class="fas fa-star"></i>
                <h3>总结收藏</h3>
                <p>智能问答生成的推理总结可以收藏，便于后续复盘病例、用药建议和生活调护建议。</p>
            </article>
        </div>
        <section class="panel help-steps">
            <h2>常用操作</h2>
            <div class="help-step-list">
                <div><strong>添加诊疗链</strong><span>进入“管理数据库” → 按疾病、证型、症状/舌脉、治法、方剂、中药依次填写 → 预览 → 确认提交。</span></div>
                <div><strong>编辑名片</strong><span>在管理表格或实体列表点击“编辑名片”，在弹窗中修改简介、上传或删除图片后保存。</span></div>
                <div><strong>查看图谱变化</strong><span>添加、删除或保存名片后，知识图谱会刷新当前账号的数据；其他用户不受影响。</span></div>
            </div>
        </section>
    `);
}

function switchQAMode(mode) {
    $('#module-qa > .page-heading .mode-switch-btn').removeClass('active');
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
    return (err.responseJSON && (err.responseJSON.message || err.responseJSON.msg)) || err.message || fallback;
}

function showToast(message, type) {
    const kind = type === 'error' ? 'error' : 'success';
    let box = $('#toast-container');
    if (!box.length) {
        $('body').append('<div id="toast-container" class="toast-container-custom"></div>');
        box = $('#toast-container');
    }
    const toast = $(`
        <div class="app-toast ${kind}">
            <i class="fas ${kind === 'error' ? 'fa-circle-exclamation' : 'fa-circle-check'}"></i>
            <span>${escapeHtml(message || (kind === 'error' ? '操作失败' : '操作成功'))}</span>
        </div>
    `);
    box.append(toast);
    setTimeout(function() {
        toast.addClass('leaving');
        setTimeout(function() { toast.remove(); }, 220);
    }, 2400);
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
