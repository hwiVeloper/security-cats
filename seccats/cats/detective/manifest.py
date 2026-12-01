"""배포본 소스 목록 (tools/make_detective_manifest.py가 만든다. 직접 고치지 않는다).

security-cats-cli doctor가 지금 파일과 비교해 손으로 옮기다 빠지거나 섞인 파일을 찾는다.
"""
VERSION = '0.1.0'
CREATED = '2026-12-01 14:02'

FILES = {
    'seccats/cats/detective/__init__.py': 'b2e58efb6b7e1d1b',
    'seccats/cats/detective/briefing.py': '4537159215a401ae',
    'seccats/cats/detective/cli.py': '4559e138e2a43b08',
    'seccats/cats/detective/conntest.py': '74e4fddb232f13fc',
    'seccats/cats/detective/core/__init__.py': 'e3b0c44298fc1c14',
    'seccats/cats/detective/core/aggregator.py': 'ac37c5c0841e47d0',
    'seccats/cats/detective/core/ai.py': 'abdb3e8b17a02d5e',
    'seccats/cats/detective/core/audit.py': 'c0ed7a00e07b3e5a',
    'seccats/cats/detective/core/collector.py': '844fbb945e9bbae5',
    'seccats/cats/detective/core/config.py': '936b644114a149aa',
    'seccats/cats/detective/core/detector.py': '747600f887ee4b3d',
    'seccats/cats/detective/core/engine.py': 'da33031c4a7fed2f',
    'seccats/cats/detective/core/history.py': '9c3ae223b16815e6',
    'seccats/cats/detective/core/integrity.py': 'feced41671c34dee',
    'seccats/cats/detective/core/ioc.py': '4f4609532feb3612',
    'seccats/cats/detective/core/mailer.py': '32400f932ff2afc1',
    'seccats/cats/detective/core/matcher.py': '9b0a18d939f4ad11',
    'seccats/cats/detective/core/models.py': 'a91077963ac4f6e4',
    'seccats/cats/detective/core/parser.py': 'b929c29e5be398b1',
    'seccats/cats/detective/core/report.py': '98d23daf7af6637b',
    'seccats/cats/detective/core/report_html.py': '81ecbc92d35ee344',
    'seccats/cats/detective/jobs.py': 'd0fa12dcc5bed8a4',
    'seccats/cats/detective/legacy.py': '1b12f05c7b0b2636',
    'seccats/cats/detective/paths.py': 'c06423dc09bbe929',
    'seccats/cats/detective/session.py': '7d0bd231205875de',
}

NAMES = {
    'seccats.cats.detective': ['APP_NAME', 'CAT'],
    'seccats.cats.detective.briefing': ['detective_briefing', 'log'],
    'seccats.cats.detective.cli': ['build_parser', 'cmd_check', 'cmd_doctor', 'cmd_ioc_normalize', 'cmd_servers_test', 'main'],
    'seccats.cats.detective.conntest': ['SAMPLE_LINES', 'run_connection_test'],
    'seccats.cats.detective.core': [],
    'seccats.cats.detective.core.aggregator': ['summarize'],
    'seccats.cats.detective.core.ai': ['ANTHROPIC_MAX_TOKENS', 'ANTHROPIC_VERSION', 'APIS', 'AiError', 'AiNote', 'NEED_MODEL', 'Prompt', 'SYSTEM_PROMPT', 'TEST_PROMPT', 'analyze', 'build_prompt', 'call', 'endpoint', 'extract_answer', 'mask_text', 'protect', 'request_body', 'test_connection', 'unprotect'],
    'seccats.cats.detective.core.audit': ['log_ai', 'log_check', 'log_email', 'log_save'],
    'seccats.cats.detective.core.collector': ['ALLOWED', 'AuthFailed', 'AuthGuard', 'BAD_OPTIONS', 'BAD_TOKENS', 'CollectError', 'HostKeyRejected', 'LocalSource', 'MAX_SAMPLE_LINES', 'PIPE_RIGHT', 'Source', 'SshSource', 'WRAPPERS', 'build_command', 'check_allowed', 'file_sha256', 'split_glob'],
    'seccats.cats.detective.core.config': ['CONFIG_VERSION', 'ConfigError', 'DEFAULT_CONFIG', 'DEFAULT_MAIL_TO', 'DEFAULT_MAIL_URL', 'PERIODS', 'SERVER_DEFAULTS', 'WILDCARDS', 'effective_ssh', 'load', 'normalize', 'password_key', 'save', 'server_by_name', 'server_logs', 'set_server_logs', 'validate'],
    'seccats.cats.detective.core.detector': ['ATTACK_TAGS', 'SEVERE_TAGS', 'Signatures', 'TAG_LABELS', 'judge'],
    'seccats.cats.detective.core.engine': ['Cancelled', 'Event', 'KST', 'MAX_DAYS', 'MAX_PARSE_ERROR_LINES', 'MAX_PARSE_ERROR_SAMPLES', 'PARSE_SAMPLE_LINES', 'check_span', 'ioc_hash', 'merge_retry', 'parse_when', 'period_range', 'run_check'],
    'seccats.cats.detective.core.history': ['REVIEW_STATES', 'SCHEMA', 'connect', 'delete', 'get', 'ip_history', 'list_checks', 'save_result', 'update_review'],
    'seccats.cats.detective.core.integrity': ['EXTRA_FILES', 'MANIFEST_FILE', 'PACKAGE', 'ROOT', 'build_manifest', 'check_files', 'check_names', 'load_manifest', 'module_name', 'public_names', 'render_manifest', 'source_files', 'text_hash'],
    'seccats.cats.detective.core.ioc': ['DRM_MARKERS', 'EncryptedFileError', 'SPECIAL_NETWORKS', 'defang', 'normalized_list', 'parse_text', 'parse_token', 'read_file', 'summary_text'],
    'seccats.cats.detective.core.mailer': ['API_VERSION', 'KST', 'MAX_FILE', 'MAX_TOTAL', 'MailError', 'MailResult', 'PATH', 'STATUS', 'build_request', 'check_addrs', 'endpoint', 'new_ord_no', 'same_code', 'send', 'sender_addr', 'split_addrs'],
    'seccats.cats.detective.core.matcher': ['Matcher'],
    'seccats.cats.detective.core.models': ['CheckRequest', 'CheckResult', 'FileInfo', 'GRADES', 'GRADE_RANK', 'IocEntry', 'IocParseResult', 'IpSummary', 'LogRecord', 'NOT_FOUND', 'ServerStatus'],
    'seccats.cats.detective.core.parser': ['EXAMPLES', 'FORMAT_HELP', 'LogFormatError', 'LogParser', 'PRESETS', 'XFF_SUFFIX', 'detect_format', 'extract_ips', 'guess_time', 'resolve_format', 'unparsed_record'],
    'seccats.cats.detective.core.report': ['MEMO', 'attachment_filename', 'console_summary', 'default_filename', 'email_html', 'email_text', 'email_title', 'has_xlsx', 'mask_query', 'reply_text', 'save', 'save_csv', 'save_xlsx', 'status_text'],
    'seccats.cats.detective.core.report_html': ['CSS', 'GRADE_TEXT', 'JS', 'build_html', 'save_html'],
    'seccats.cats.detective.jobs': ['Busy', 'HOSTKEY_TIMEOUT_SEC', 'Job', 'JobRunner'],
    'seccats.cats.detective.legacy': ['import_iptrace'],
    'seccats.cats.detective.paths': ['BASE', 'CONFIG_DIR', 'CONFIG_FILE', 'KNOWN_HOSTS', 'LOGS_DIR', 'OUT_DIR', 'RULES_DIR', 'base_dir', 'bundled_dir', 'ensure_runtime_files', 'resolve'],
    'seccats.cats.detective.session': ['ASCII_ONLY', 'EMPTY', 'SAME_AS_FAILED', 'Session'],
}
