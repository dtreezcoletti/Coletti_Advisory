const PAGE_META = {
  today: {
    title: 'Start My Day',
    subtitle: 'A read-only executive view of registered owner attention, blockers, and institutional posture.'
  },
  decisions: {
    title: 'Decision Center',
    subtitle: 'Review items recorded in the authoritative Owner Attention register. Decisions remain inside existing governed workflows.'
  },
  status: {
    title: 'Institutional Status',
    subtitle: 'A read-only view of registered implementation, controls, case lifecycle, and release posture.'
  }
};

const esc = (value = '') => String(value ?? '').replace(/[&<>"']/g, character => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
}[character]));

function stateFor(value) {
  const raw = String(value ?? '').trim().toUpperCase();
  if (!raw || raw === 'UNVERIFIED') return 'UNVERIFIED';
  if (raw === 'VERIFIED' || raw === 'PASSED' || raw === 'PASS') return 'VERIFIED';
  if (/BLOCK|FAIL|DRIFT|OUTAGE|ERROR/.test(raw)) return 'BLOCKED';
  if (/NOT_READY|CLOSED|CANDIDATE|PENDING|PROPOSED|WAITING/.test(raw)) return 'NOT_READY';
  return 'REGISTERED';
}

function stateBadge(value) {
  const label = String(value ?? '').trim().toUpperCase() || 'UNVERIFIED';
  const state = stateFor(label).toLowerCase().replace('_', '-');
  return '<span class="owner-exec-state owner-exec-state--' + state + '">' + esc(label) + '</span>';
}

function metricCard(label, value, detail, state = 'REGISTERED') {
  const available = value !== null && value !== undefined;
  return '<article class="owner-exec-metric">' +
    '<div class="owner-exec-metric-value">' + esc(available ? value : '—') + '</div>' +
    '<div class="owner-exec-metric-label">' + esc(label) + '</div>' +
    '<p class="owner-exec-metric-detail">' + esc(detail) + '</p>' +
    stateBadge(available ? state : 'UNVERIFIED') +
  '</article>';
}

function panel(title, subtitle, body) {
  return '<section class="owner-exec-panel">' +
    '<div class="owner-exec-panel-head"><div><h2>' + esc(title) + '</h2>' +
    (subtitle ? '<p>' + esc(subtitle) + '</p>' : '') +
    '</div></div>' + body + '</section>';
}

function notice(message, state = 'UNVERIFIED') {
  return '<div class="owner-exec-notice">' + stateBadge(state) + '<p>' + esc(message) + '</p></div>';
}

function dateText(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('en-US', {
    month: 'short', day: 'numeric', year: 'numeric'
  }).format(date);
}

function countValue(source, key) {
  if (!source || !Object.prototype.hasOwnProperty.call(source, key) || source[key] === null || source[key] === undefined) {
    return null;
  }
  const value = Number(source[key]);
  return Number.isFinite(value) ? value : null;
}

function infoGrid(rows) {
  return '<div class="owner-exec-info-grid">' + rows.map(row =>
    '<div class="owner-exec-info-item"><span>' + esc(row[0]) + '</span>' +
    '<strong>' + esc(row[1] ?? '—') + '</strong>' +
    stateBadge(row[2] ?? (row[1] === null || row[1] === undefined ? 'UNVERIFIED' : 'REGISTERED')) +
    '</div>'
  ).join('') + '</div>';
}

function tableHtml(headers, rows, emptyMessage) {
  if (!rows) return notice('This section was not included in the Owner snapshot. No values are inferred.', 'UNVERIFIED');
  if (!rows.length) return notice(emptyMessage || 'No records are registered in this section.', 'REGISTERED');
  return '<div class="owner-exec-table-wrap"><table class="owner-exec-table"><thead><tr>' +
    headers.map(header => '<th>' + esc(header) + '</th>').join('') +
    '</tr></thead><tbody>' + rows.map(row =>
      '<tr>' + row.map(cell => '<td>' + cell + '</td>').join('') + '</tr>'
    ).join('') + '</tbody></table></div>';
}

function sortedAttention(items) {
  return items.slice().sort((left, right) => {
    const leftTime = left.due_at ? Date.parse(left.due_at) : Number.POSITIVE_INFINITY;
    const rightTime = right.due_at ? Date.parse(right.due_at) : Number.POSITIVE_INFINITY;
    return leftTime - rightTime;
  });
}

function attentionMarkup(items) {
  if (!Array.isArray(items)) {
    return notice('The Owner Attention register was not returned. Its status is unverified.', 'UNVERIFIED');
  }
  if (!items.length) {
    return notice('No owner-attention items are registered in this snapshot. This does not establish that every other operational queue is clear.', 'REGISTERED');
  }
  return '<div class="owner-exec-list">' + sortedAttention(items).map(item =>
    '<article class="owner-exec-list-item"><div class="owner-exec-list-main">' +
    '<strong>' + esc(item.title || item.category || 'Owner attention item') + '</strong>' +
    '<p>' + esc(item.description || item.category || 'No description is registered.') + '</p>' +
    '<span class="owner-exec-meta">' +
    (item.category ? esc(item.category) + ' · ' : '') +
    (item.case_id ? 'Case ' + esc(item.case_id) + ' · ' : '') +
    'Due ' + esc(dateText(item.due_at)) +
    '</span></div><div class="owner-exec-list-state">' +
    stateBadge(item.status || 'REGISTERED') +
    (item.priority ? '<span class="owner-exec-priority">' + esc(item.priority) + '</span>' : '') +
    '</div></article>'
  ).join('') + '</div>';
}

function workflowLinks() {
  const links = [
    ['Consultations', '/admin/consultations', 'Existing consultation review and approval workflow.'],
    ['Publication Controls', '/admin/publications', 'Existing publication review and release controls.'],
    ['Procedures & SOPs', '/admin/procedures', 'Registered procedures and approval state.'],
    ['Audit Trail', '/admin/audit', 'Recorded operational mutation history.'],
    ['System Health', '/admin/health', 'Recorded component health observations.']
  ];
  return '<div class="owner-exec-link-grid">' + links.map(link =>
    '<a class="owner-exec-link-card" href="#' + link[1] + '">' +
    '<strong>' + esc(link[0]) + ' <span aria-hidden="true">↗</span></strong>' +
    '<span>' + esc(link[2]) + '</span></a>'
  ).join('') + '</div>';
}

function renderToday(snapshot) {
  const attention = Array.isArray(snapshot.owner_attention) ? snapshot.owner_attention : null;
  const pipeline = snapshot.matter_review_pipeline || null;
  const dispatcher = snapshot.dispatcher || null;
  const implementation = Array.isArray(snapshot.implementation?.items) ? snapshot.implementation.items : null;
  const activeStates = Array.isArray(snapshot.active_case_state) ? snapshot.active_case_state : null;
  const blockers = implementation
    ? implementation.filter(item => item.blocker || String(item.implementation_state || '').toUpperCase() === 'BLOCKED').length
    : null;
  const metrics = [
    metricCard('Owner attention', attention ? attention.length : null, 'Items in the Owner Attention register.', 'REGISTERED'),
    metricCard('Registered cases', countValue(pipeline, 'cases'), 'Matter Review Pipeline register count.'),
    metricCard('Active checkpoints', activeStates ? activeStates.length : null, 'Non-terminal case lifecycle checkpoints.', 'REGISTERED'),
    metricCard('Implementation blockers', blockers, 'Items with a registered blocker in the Implementation Matrix.')
  ].join('');
  const ordered = attention ? sortedAttention(attention) : [];
  const nextItem = ordered[0];
  const nextMarkup = nextItem
    ? '<div class="owner-exec-next"><span class="owner-exec-kicker">Next registered owner item</span><strong>' +
      esc(nextItem.title || nextItem.category || 'Owner attention item') + '</strong><p>' +
      esc(nextItem.description || 'No additional description is registered.') + '</p><div>' +
      stateBadge(nextItem.status || 'REGISTERED') + '<span class="owner-exec-meta">Due ' +
      esc(dateText(nextItem.due_at)) + '</span></div></div>'
    : notice(attention ? 'No next item is registered in the Owner Attention register.' : 'Next action is unverified because the Owner Attention register was not returned.', attention ? 'REGISTERED' : 'UNVERIFIED');
  const release = snapshot.release || {};
  const profile = snapshot.production_profile || {};
  const releaseRows = [
    ['Release status', release.status || profile.release_status || null, stateFor(release.status || profile.release_status)],
    ['Environment', release.stage || profile.environment || null, 'REGISTERED'],
    ['Production authorization', release.production_authorized === true ? 'Yes' : release.production_authorized === false ? 'No' : null, release.production_authorized === true ? 'REGISTERED' : release.production_authorized === false ? 'NOT_READY' : 'UNVERIFIED'],
    ['Security gate', profile.security_gate || null, stateFor(profile.security_gate)],
    ['Human release approval', release.human_approval_required === true ? 'Required' : release.human_approval_required === false ? 'Not required' : null, release.human_approval_required === null || release.human_approval_required === undefined ? 'UNVERIFIED' : 'REGISTERED']
  ];
  return {
    title: PAGE_META.today.title,
    subtitle: PAGE_META.today.subtitle,
    body: '<div class="owner-exec-metrics">' + metrics + '</div>' +
      panel('Owner Attention', 'Read-only items recorded for Owner attention.', attentionMarkup(attention)) +
      '<div class="owner-exec-two-col">' +
      panel('Next item', 'The earliest due item in the registered Owner Attention list.', nextMarkup) +
      panel('Release posture', 'Values from the authoritative release and production-profile snapshot.', infoGrid(releaseRows)) +
      '</div>' +
      panel('Open an existing workflow', 'Navigation only. No new action path is introduced here.', workflowLinks()) +
      '<p class="owner-exec-source">Source: owner_implementation_snapshot · Owner-only RPC · read-only.</p>'
  };
}

function renderDecisions(snapshot) {
  const attention = Array.isArray(snapshot.owner_attention) ? snapshot.owner_attention : null;
  return {
    title: PAGE_META.decisions.title,
    subtitle: PAGE_META.decisions.subtitle,
    body: panel('Owner Decision & Attention Register', 'Items explicitly recorded with owner_required = true in the authoritative register.', attentionMarkup(attention)) +
      '<div class="owner-exec-notice owner-exec-boundary">' +
      stateBadge('REGISTERED') +
      '<p>This register is not represented as a complete substitute for every operational queue. Consultation, publication, security, and procedure decisions remain in their existing workflows.</p>' +
      '</div>' +
      panel('Existing governed workflows', 'Open the underlying workflow to review its authoritative records and use its existing permission checks.', workflowLinks()) +
      '<p class="owner-exec-source">Read-only projection. This page contains no approve, reject, send, assign, or release controls.</p>'
  };
}

function renderStatus(snapshot) {
  const profile = snapshot.production_profile || null;
  const release = snapshot.release || null;
  const pipeline = snapshot.matter_review_pipeline || null;
  const controls = snapshot.controls || null;
  const dispatcher = snapshot.dispatcher || null;
  const implementation = Array.isArray(snapshot.implementation?.items) ? snapshot.implementation.items : null;
  const activeStates = Array.isArray(snapshot.active_case_state) ? snapshot.active_case_state : null;

  const releaseRows = [
    ['Release status', release?.status || profile?.release_status || null, stateFor(release?.status || profile?.release_status)],
    ['Environment', release?.stage || profile?.environment || null, 'REGISTERED'],
    ['Target tier', profile?.target_tier || null, 'REGISTERED'],
    ['Production authorized', release?.production_authorized === true ? 'Yes' : release?.production_authorized === false ? 'No' : null, release?.production_authorized === true ? 'REGISTERED' : release?.production_authorized === false ? 'NOT_READY' : 'UNVERIFIED'],
    ['Human approval required', release?.human_approval_required === true ? 'Yes' : release?.human_approval_required === false ? 'No' : null, release?.human_approval_required === null || release?.human_approval_required === undefined ? 'UNVERIFIED' : 'REGISTERED'],
    ['Security gate', profile?.security_gate || null, stateFor(profile?.security_gate)],
    ['Security mode', profile?.security_mode || null, 'REGISTERED'],
    ['Owner-only production', profile?.owner_only_production === true ? 'Yes' : profile?.owner_only_production === false ? 'No' : null, profile?.owner_only_production === null || profile?.owner_only_production === undefined ? 'UNVERIFIED' : 'REGISTERED'],
    ['External client access', profile?.external_client_access === true ? 'Yes' : profile?.external_client_access === false ? 'No' : null, profile?.external_client_access === null || profile?.external_client_access === undefined ? 'UNVERIFIED' : 'REGISTERED']
  ];

  const pipelineFields = [
    ['Cases', 'cases'], ['Sources', 'sources'], ['Source snapshots', 'snapshots'],
    ['Reconstructions', 'reconstructions'], ['Fresh-eyes audits', 'fresh_eyes_audits'],
    ['Open variances', 'open_variances'], ['Reconciliations', 'reconciliations'],
    ['Findings', 'findings'], ['Publication gates', 'publication_gates'], ['Reports', 'reports']
  ];
  const pipelineRows = pipelineFields.map(field => [
    esc(field[0]), esc(countValue(pipeline, field[1]) ?? '—'),
    stateBadge(countValue(pipeline, field[1]) === null ? 'UNVERIFIED' : 'REGISTERED')
  ]);

  const controlFields = [
    ['Active controls', 'active'], ['Verified controls', 'verified'],
    ['Open drift records', 'drift'], ['Open remediation items', 'remediation_open']
  ];
  const controlRows = controlFields.map(field => [
    esc(field[0]), esc(countValue(controls, field[1]) ?? '—'),
    stateBadge(countValue(controls, field[1]) === null ? 'UNVERIFIED' : 'REGISTERED')
  ]);

  const dispatcherFields = [
    ['Pending / routed / running', 'pending'], ['Blocked', 'blocked'],
    ['Failed', 'failed'], ['Enabled workers', 'workers_enabled']
  ];
  const dispatcherRows = dispatcherFields.map(field => [
    esc(field[0]), esc(countValue(dispatcher, field[1]) ?? '—'),
    stateBadge(countValue(dispatcher, field[1]) === null ? 'UNVERIFIED' : 'REGISTERED')
  ]);

  const implementationRows = implementation && implementation.length
    ? implementation.map(item => [
      esc(item.implementation_id || '—'),
      '<strong>' + esc(item.requirement_title || 'Untitled requirement') + '</strong>' +
        '<div class="owner-exec-meta">' + esc(item.source_record_key || '') + '</div>',
      stateBadge(item.implementation_state || 'UNVERIFIED'),
      esc(item.policy_status || '—'),
      esc(item.database_status || '—'),
      esc(item.code_status || '—'),
      esc(item.workflow_status || '—'),
      esc(item.human_control_status || '—'),
      esc(item.test_status || '—'),
      '<strong>' + esc(item.blocker || item.next_action || '—') + '</strong>'
    ])
    : implementation ? [] : null;

  const lifecycleRows = activeStates && activeStates.length
    ? activeStates.map(item => [
      esc(item.case_id || '—'), esc(item.checkpoint_key || '—'),
      stateBadge(item.status || 'UNVERIFIED'), esc(item.blocking_reason || '—'),
      esc(dateText(item.last_transition_at))
    ])
    : activeStates ? [] : null;

  const pipelineTable = pipelineRows.length
    ? '<div class="owner-exec-table-wrap"><table class="owner-exec-table"><thead><tr><th>Pipeline measure</th><th>Registered count</th><th>Evidence state</th></tr></thead><tbody>' +
      pipelineRows.map(row => '<tr>' + row.map(cell => '<td>' + cell + '</td>').join('') + '</tr>').join('') +
      '</tbody></table></div>'
    : notice('Matter Review Pipeline counts are unverified.', 'UNVERIFIED');

  const controlsTable = controlRows.length
    ? '<div class="owner-exec-table-wrap"><table class="owner-exec-table"><thead><tr><th>Control measure</th><th>Registered count</th><th>Evidence state</th></tr></thead><tbody>' +
      controlRows.map(row => '<tr>' + row.map(cell => '<td>' + cell + '</td>').join('') + '</tr>').join('') +
      '</tbody></table></div>'
    : notice('Control counts are unverified.', 'UNVERIFIED');

  const dispatcherTable = dispatcherRows.length
    ? '<div class="owner-exec-table-wrap"><table class="owner-exec-table"><thead><tr><th>Dispatcher measure</th><th>Registered count</th><th>Evidence state</th></tr></thead><tbody>' +
      dispatcherRows.map(row => '<tr>' + row.map(cell => '<td>' + cell + '</td>').join('') + '</tr>').join('') +
      '</tbody></table></div>'
    : notice('Dispatcher counts are unverified.', 'UNVERIFIED');

  return {
    title: PAGE_META.status.title,
    subtitle: PAGE_META.status.subtitle,
    body: panel('Release & production profile', 'Manifest values are recorded state, not independent deployment verification.', infoGrid(releaseRows)) +
      '<div class="owner-exec-two-col">' +
      panel('Matter Review Pipeline', 'Counts returned by the Owner snapshot; zero is shown only when the source returns zero.', pipelineTable) +
      panel('Control posture', 'Registered control and remediation counts.', controlsTable) +
      '</div>' +
      panel('Dispatcher posture', 'Registered execution-request and worker counts.', dispatcherTable) +
      panel('Implementation Matrix', 'Registered implementation state and next action. Operational labels are not treated as independent verification.', tableHtml(
        ['ID', 'Requirement', 'State', 'Policy', 'Database', 'Code', 'Workflow', 'Human control', 'Tests', 'Blocker / next action'],
        implementationRows,
        'No implementation items are registered in this snapshot.'
      )) +
      panel('Active case lifecycle', 'Non-terminal checkpoints returned by the authoritative lifecycle state.', tableHtml(
        ['Case', 'Checkpoint', 'State', 'Blocking reason', 'Last transition'],
        lifecycleRows,
        'No active case checkpoints are registered in this snapshot.'
      )) +
      '<div class="owner-exec-notice owner-exec-boundary">' + stateBadge('NOT_READY') +
      '<p>Financial performance, revenue, and payment readiness are not inferred from operational counts. Use the separate Billing workflow; these records are not financial statements.</p></div>' +
      '<p class="owner-exec-source">Source: owner_implementation_snapshot · Owner-only RPC · read-only. No production release or configuration change is performed here.</p>'
  };
}

export async function renderOwnerExecutivePage(view, supabase) {
  const meta = PAGE_META[view];
  if (!meta) return { title: 'Owner Portal', subtitle: '', body: notice('This Owner Portal page is not registered.', 'UNVERIFIED') };

  const { data, error } = await supabase.rpc('owner_implementation_snapshot');
  if (error || !data || typeof data !== 'object') {
    return {
      title: meta.title,
      subtitle: meta.subtitle,
      body: panel('Owner snapshot unavailable', 'No metrics are inferred when the authoritative source cannot be read.',
        notice('The Owner-only Institutional Snapshot could not be verified. Counts and operational status are unavailable until the source responds.', 'BLOCKED'))
    };
  }

  if (view === 'today') return renderToday(data);
  if (view === 'decisions') return renderDecisions(data);
  return renderStatus(data);
}
