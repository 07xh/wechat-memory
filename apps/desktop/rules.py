"""Business rules migrated from 07xh/Academic-OS 3cd8b7f."""
from datetime import date, datetime, timedelta, timezone
import re
import urllib.parse

MEDIA_MARKUP = re.compile(r"(?:<|&lt;)\s*/?(?:msg|img|videomsg|voicemsg|emoji|appmsg)\b|\baeskey\s*=", re.I)
def redact_media_markup(text: str) -> str:
    """Discard the raw media fragment before including a message in task content."""
    match = MEDIA_MARKUP.search(text)
    if not match:
        return text
    prefix = text[:match.start()].rstrip()
    # Older formatters placed a reply author and raw media on the same line.
    prefix = re.sub(r"\s*↳\s*回复[^\r\n]*$", "", prefix).rstrip()
    return (prefix + " " if prefix else "") + "[引用媒体]"
CHINA = timezone(timedelta(hours=8))

MAX_LINKS = 3

MAX_LINK_LEN = 512

TASK_RULES = (
    ("exam", re.compile(r"考试|测验|考核|期中|期末|补考", re.I)),
    ("signup", re.compile(r"报名|登记|申请|预约|填报", re.I)),
    ("activity", re.compile(r"签到|打卡|活动|宣讲会|全体到场|全员参加|集体集合|查寝接龙|讲座|会议|班会|年级大会|大会|例会|查寝|查宿|晚点名|宿舍检查|卫生检查|内务检查|竞赛|比赛", re.I)),
    ("homework", re.compile(r"作业|实验报告|课程报告|提交|上交|截止|ddl|互评|作图|结课", re.I)),
)

SUPPLEMENT_ACTION = re.compile(r"补充说明|补充通知|补充一下|另附|附加说明|地点改为|教室改为|时间改为", re.I)

# A meeting preparation note is not a new meeting or a submission deadline.
MEETING_KIND = re.compile(r"班会|年级大会|例会|会议")
MEETING_ANNOUNCEMENT = re.compile(r"(?:召开|举行|组织召开)[^，,。！？!?；;\n]{0,30}(?:班会|年级大会|例会|会议)")
MEETING_PREPARATION = re.compile(
    r"(?:记得|请|务必|必须|需要|别忘了)[^，,。！？!?；;\n]{0,15}(?:带|携带|自备)"
    r"|(?:现场|当场)[^，,。！？!?；;\n]{0,15}(?:填表|填[^，,。！？!?；;\n]{0,8}表格?)"
)
SEPARATE_DEADLINE = re.compile(r"截止|截至|不晚于|最迟|之前|以前|班会前|会前|点前|[：:]\d{2}前|提前(?:提交|上交)|在线提交")

IGNORE_TASK_WORDS = re.compile(r"已收齐", re.I)

CANCEL_ACTION = re.compile(r"取消|作废|撤销|终止|不再举行|不再开展|无需提交|不需要提交|不用提交|不必提交|(?:不用|无需|不必)(?:再)?交了|无需报名|不需要报名|不用报名|不再收取", re.I)

CORRECTION_ACTION = re.compile(r"更正|修正|纠正|以.{1,12}为准|原定.{0,12}(?:有误|错误)", re.I)

RESCHEDULE_ACTION = re.compile(r"延期|推迟|延后|顺延|改期|改到|改为|改成|调整到|调整为|更改为|变更为|截止(?:时间|日期)?(?:改为|改到|调整为|调整到)|延长(?:至|到)|提前(?:至|到)", re.I)

LINK_URL = re.compile(
    r"https://[^\s<>\"'`\x5c\x7f\u2e80-\u9fff\ufe30-\ufe4f\uff00-\uffef]+", re.I)

LINK_TRAIL_PUNCT = ".,;:!?\u2026\u00b7\u2014\u201d\uff0c\u3002\uff1b\uff01\uff1f\u3001\uff09)]}\u3011\u300d\u300f\u3009"

SENSITIVE_SUBSTR = re.compile(
    r"token|secret|password|passwd|credential|jwt|bearer|oauth|ticket|accesskey|"
    r"authkey|passticket|sessionid|jsessionid|cookie|signature", re.I)

SENSITIVE_PARAM = re.compile(
    r"(?:^|[_-])(?:auth|authorization|session|sessionid|sid|sig|signature|sas|"
    r"apikey|api[_-]?key|api[_-]?secret|code|key|pass|pwd|ticket|access[_-]?key|"
    r"auth[_-]?key|pass[_-]?ticket)(?:$|[_-])", re.I)

PERCENT_INVALID = re.compile(r"%(?![0-9A-Fa-f]{2})")

CLEAN_URL = re.compile(r"https?://\S+", re.I)

CLEAN_PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")

CLEAN_LONG_ID = re.compile(r"(?<!\d)\d{8,}(?!\d)")

CLEAN_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")

DAY_ISO = re.compile(r"(?<!\d)(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})(?!\d)日?")

DAY_SHORT = re.compile(r"(?<!\d)(\d{1,2})(?:月|[./])(\d{1,2})(?!\d)(?:日|号)?")

def contract_text(value: str, max_units: int) -> str:
    """Match the Cloudflare JS contract's UTF-16 unit limit, not Python len().

    JavaScript counts emoji and other non-BMP glyphs as two string units.
    Do not retain C0 control characters rejected by the server.
    """
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    remaining = max_units
    output = []
    for char in value:
        units = 2 if ord(char) > 0xFFFF else 1
        if units > remaining:
            break
        output.append(char)
        remaining -= units
    return "".join(output).strip()

def _month_end(year: int, month: int) -> date:
    if month == 12:
        return date(year, 12, 31)
    return date(year, month + 1, 1) - timedelta(days=1)

def _parse_short_calendar_date(month: int, day: int, sent: date) -> date | None:
    try:
        parsed = date(sent.year, month, day)
    except ValueError:
        return None
    if (sent - parsed).days > 30:
        try:
            parsed = date(sent.year + 1, month, day)
        except ValueError:
            return None
    return parsed

NOTICE_CLOCK = re.compile(
    r"[ \t]*(?:[（(](?:本|这|下)?(?:周|星期|礼拜)[一二三四五六日天][）)]|[）)])?"
    r"[ \t]*(?P<period>凌晨|早上|上午|中午|下午|傍晚|晚上|晚|夜间)?[ \t]*"
    r"(?P<hour>\d{1,2}|[一二三四五六七八九十两]{1,3})"
    r"(?:[:：](?P<minute>\d{2})(?!\d)|[点时](?P<spoken_minute>半|[0-5]?\d分?)?(?!\d))"
)

def _notice_clock(text: str, date_end: int, expression: str):
    match = NOTICE_CLOCK.match(text, date_end)
    if not match:
        return None
    raw_hour = match["hour"]
    numbers = dict(zip("一二三四五六七八九", range(1, 10)))
    numbers["两"] = 2
    if raw_hour.isascii():
        hour = int(raw_hour)
    elif "十" in raw_hour:
        tens, units = raw_hour.split("十", 1)
        hour = 10 * numbers.get(tens, 1) + numbers.get(units, 0)
    elif raw_hour in numbers:
        hour = numbers[raw_hour]
    else:
        return None
    minute = match["minute"] or (match["spoken_minute"] or "0").rstrip("分")
    minute = 30 if minute == "半" else int(minute)
    period = match["period"] or ("晚上" if expression in ("今晚", "明晚") else "")
    if period in ("下午", "傍晚", "晚上", "晚", "夜间") and 1 <= hour < 12:
        hour += 12
    elif period == "中午" and 1 <= hour <= 2:
        hour += 12
    elif period == "凌晨" and hour == 12:
        hour = 0
    if 0 <= hour < 24 and 0 <= minute < 60:
        return f"{hour:02}:{minute:02}", match.end()
    return None

def due_date(text: str, sent_ts: int, *, absolute_only: bool = False) -> dict:
    """Parse the last explicit/relative date phrase in a message.

    A vague period such as "下周" is deliberately marked ambiguous; it is
    never converted into an invented deadline. When a message corrects an
    earlier date, the last date expression wins.
    """
    sent = datetime.fromtimestamp(sent_ts, CHINA).date()
    candidates: list[tuple[int, int, date | None, str]] = []

    def add(pattern, parser):
        for match in pattern.finditer(text):
            parsed = parser(match)
            if parsed is not False:
                candidates.append((match.start(), match.end(), parsed, match.group(0)))

    iso_matches = list(DAY_ISO.finditer(text))
    for match in iso_matches:
        try:
            year, month, day = (int(part) for part in match.groups())
            parsed = date(year, month, day)
        except ValueError:
            continue
        candidates.append((match.start(), match.end(), parsed, match.group(0)))

    for match in DAY_SHORT.finditer(text):
        if any(parent.start() <= match.start() and match.end() <= parent.end()
               for parent in iso_matches):
            continue
        parsed = _parse_short_calendar_date(int(match.group(1)), int(match.group(2)), sent)
        if parsed is not None:
            candidates.append((match.start(), match.end(), parsed, match.group(0)))

    def offset_days(days):
        return lambda match: sent + timedelta(days=days)

    add(re.compile(r"大后天"), offset_days(3))
    add(re.compile(r"(?<!大)后天"), offset_days(2))
    add(re.compile(r"明天|明日|明晚"), offset_days(1))
    add(re.compile(r"今天|今日|今晚"), offset_days(0))

    weekdays = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
    week_start = sent - timedelta(days=sent.weekday())

    add(re.compile(r"下(?:周末|星期末|礼拜末)"),
        lambda match: week_start + timedelta(days=13))
    add(re.compile(r"(?:本|这)(?:周末|星期末|礼拜末)|(?<!下)周末"),
        lambda match: week_start + timedelta(days=6))
    add(re.compile(r"下(?:周|星期|礼拜)([一二三四五六日天])"),
        lambda match: week_start + timedelta(days=7 + weekdays[match.group(1)]))
    add(re.compile(r"(?:本|这)(?:周|星期|礼拜)([一二三四五六日天])"),
        lambda match: week_start + timedelta(days=weekdays[match.group(1)]))
    add(re.compile(r"(?<!下)(?<!本)(?<!这)(?:周|星期|礼拜)([一二三四五六日天])"),
        lambda match: sent + timedelta(days=(weekdays[match.group(1)] - sent.weekday()) % 7))

    def next_month_end(_match):
        year, month = (sent.year + 1, 1) if sent.month == 12 else (sent.year, sent.month + 1)
        return _month_end(year, month)

    add(re.compile(r"下(?:个月|月)(?:底|末)"), next_month_end)
    add(re.compile(r"(?:本月底|本月末|这月底|这月末|(?<!下个)(?<!下)月底)"),
        lambda match: _month_end(sent.year, sent.month))

    def add_calendar_days(match):
        count = int(match.group(1))
        return sent + timedelta(days=count) if 1 <= count <= 365 else False

    add(re.compile(r"(?<!\d)(\d{1,3})\s*天后"), add_calendar_days)

    def add_weeks(match):
        count = int(match.group(1))
        return sent + timedelta(days=count * 7) if 1 <= count <= 52 else False

    add(re.compile(r"(?<!\d)(\d{1,2})\s*周后"), add_weeks)
    chinese_weeks = {"一": 1, "两": 2, "二": 2, "三": 3, "四": 4}
    add(re.compile(r"([一两二三四])周后"),
        lambda match: sent + timedelta(days=chinese_weeks[match.group(1)] * 7))

    def add_workdays(match):
        count = int(match.group(1))
        if not 1 <= count <= 60:
            return False
        result = sent
        while count:
            result += timedelta(days=1)
            if result.weekday() < 5:
                count -= 1
        return result

    add(re.compile(r"(?<!\d)(\d{1,2})\s*个工作日后"), add_workdays)

    ambiguous_patterns = (
        re.compile(r"下(?:周|星期|礼拜)(?![一二三四五六日天末])"),
        re.compile(r"(?:本|这)(?:周|星期|礼拜)(?![一二三四五六日天末])"),
        re.compile(r"下(?:个月|月)(?!底|末)"),
        re.compile(r"(?:本月|这月)(?!底|末)"),
    )
    for pattern in ambiguous_patterns:
        for match in pattern.finditer(text):
            candidates.append((match.start(), match.end(), None, match.group(0)))

    def is_opening_date(item):
        start, end = item[:2]
        separators = list(re.finditer(r"[，,。；;！？!?\n]", text))
        left = max((m.end() for m in separators if m.end() <= start), default=0)
        right = min((m.start() for m in separators if m.start() >= end), default=len(text))
        clause = text[left:right]
        opening = re.compile(r"开启|开放|开通|开始|启动")
        deadline_action = re.compile(r"截止|截至|最迟|不晚于|之前|以前|提交|上交|补交|交齐|完成")
        if not opening.search(clause):
            return False
        if not deadline_action.search(clause):
            return True
        next_date = min((other[0] for other in candidates if other[0] >= end), default=right)
        following = text[end:min(right, next_date)]
        if re.search(r"(?:之前|以前|前)[^。！？!?；;\n]{0,8}(?:提交|上交|补交|交齐|完成)", following):
            return False
        open_match = opening.search(following)
        deadline_match = deadline_action.search(following)
        if open_match and (deadline_match is None or open_match.start() < deadline_match.start()):
            return True
        return bool(re.search(r"(?:开启|开放|开通|开始|启动)(?:时间)?(?:为|是|在|于|：|:|\s)*$", text[left:start]))

    if absolute_only:
        explicit_dates = {match.span() for match in iso_matches}
        explicit_dates.update(match.span() for match in DAY_SHORT.finditer(text))
        candidates = [item for item in candidates if item[:2] in explicit_dates]
    candidates = [item for item in candidates if not is_opening_date(item)]
    if not candidates:
        return {"precision": "unknown"}

    # Prefer a date attached to the final change instruction, not an older
    # date mentioned later as context (for example: "改到下周一（原定11月6日）").
    raw_change_cues = list(re.finditer(
        r"延期(?:到|至)|推迟(?:到|至)|延后(?:到|至)|顺延(?:到|至)|改期(?:到|至)|改到|"
        r"调整(?:到|至|为)|更改(?:到|至|为)|变更(?:到|至|为)|延长(?:到|至)|提前(?:到|至)|"
        r"更正(?:为|到)|修正(?:为|到)|纠正(?:为|到)|改为|新截止日期(?:为|是)?|"
        r"延期|推迟|延后|顺延|改期|提前|更正|修正|纠正",
        text,
    ))
    change_cues = [
        cue for cue in raw_change_cues
        if not re.search(
            r"(?:不要|请勿|禁止|未|并未|没有|无需|不必|不用|不再)\s*$",
            text[max(0, cue.start() - 8):cue.start()],
        )
    ]

    def is_original_date(position):
        prefix = text[max(0, position - 24):position]
        return bool(re.search(
            r"(?:原定|原计划|原截止(?:日期|时间)?|原日期|原来(?:是|定为))[^，,；;。]{0,12}$",
            prefix,
        ))

    chosen = None
    if change_cues:
        last_cue = change_cues[-1]
        preferred = [
            item for item in candidates
            if item[0] >= last_cue.end() and not is_original_date(item[0])
        ]
        if preferred:
            clause = re.search(r"[，,。；;！？!?\n]", text[last_cue.end():])
            boundary = last_cue.end() + clause.start() if clause else len(text)
            same_clause = [item for item in preferred if item[0] < boundary]
            if same_clause:
                chosen = max(same_clause, key=lambda item: (item[0], item[1]))
            else:
                chosen = min(preferred, key=lambda item: (item[0], -item[1]))
        else:
            non_original = [item for item in candidates if not is_original_date(item[0])]
            if non_original:
                chosen = max(non_original, key=lambda item: (item[0], item[1]))
    else:
        def deadline_rank(item):
            start, end, parsed, expression = item
            clock = _notice_clock(text, end, expression) if parsed is not None else None
            left = text[max(0, start - 25):start]
            right = text[(clock[1] if clock else end):]
            if re.search(r"(?:截止(?:日期|时间)?|截至|最迟|不晚于|递交时间|投稿时间)"
                         r"(?:为|是|于|到|至|[:：]|[ \t])*$", left):
                return 3
            if re.match(r"[ \t]*(?:前|以前|之前|截止)", right):
                return 3
            return 2 if clock else 0

        chosen = max(candidates, key=lambda item: (deadline_rank(item), item[0], item[1]))

    if chosen is None:
        return {"precision": "unknown"}
    _, end, parsed, expression = chosen
    if parsed is None:
        return {"precision": "ambiguous", "expression": expression}
    result = {"precision": "date", "date": parsed.isoformat()}
    clock = _notice_clock(text, end, expression)
    if clock:
        result["time"] = clock[0]
    return result

def _sensitive_params(raw: str) -> bool:
    """True when a query/fragment carries a credential-style parameter name."""
    for piece in re.split(r"[&;]", raw):
        if not piece:
            continue
        raw_name = piece.split("=", 1)[0]
        # Malformed percent-encoding is treated as unvalidatable and dropped,
        # matching the JavaScript contract's decode failure behaviour.
        if PERCENT_INVALID.search(raw_name):
            return True
        try:
            # errors="strict" mirrors JavaScript decodeURIComponent: byte
            # sequences that are not valid UTF-8 (e.g. %FF) raise instead of
            # being replaced, so both ends reject the same URLs.
            name = urllib.parse.unquote(raw_name, errors="strict").strip()
        except UnicodeDecodeError:
            return True
        if name and (SENSITIVE_SUBSTR.search(name) or SENSITIVE_PARAM.search(name)):
            return True
    return False

def extract_https_links(text: str) -> list[str]:
    """Extract at most MAX_LINKS validated HTTPS links from a message body.

    Validation is structural only and mirrors the cloud contract's WHATWG
    URL checks (scheme, hostname, no credentials, numeric port in range, no
    credential-style query/fragment parameters such as ?token= or
    #access_token=). Links are never opened, previewed or fetched; only
    their literal text is kept for later human review.
    """
    seen: set[str] = set()
    links: list[str] = []
    for match in LINK_URL.finditer(redact_media_markup(text)):
        url = match.group(0)
        while url and url[-1] in LINK_TRAIL_PUNCT:
            url = url[:-1]
        # Markdown/wiki style "(see https://x/a)" keeps the closing bracket
        # out; an unbalanced opening paren means it was never part of the URL.
        while url.count("(") > url.count(")"):
            url = url[:-1]
            while url and url[-1] in LINK_TRAIL_PUNCT:
                url = url[:-1]
        if not 12 <= len(url) <= MAX_LINK_LEN or url in seen:
            continue
        try:
            parts = urllib.parse.urlsplit(url)
            port = parts.port
        except ValueError:
            continue
        if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
            continue
        if port is not None and not 0 <= port <= 65535:
            continue
        if _sensitive_params(parts.query) or _sensitive_params(parts.fragment):
            continue
        if any(ord(ch) < 0x20 or ch == "\x7f" for ch in url):
            continue
        seen.add(url)
        links.append(url)
        if len(links) >= MAX_LINKS:
            break
    return links

def redact_message(text: str, max_units: int = 2000) -> str:
    """Redact contact details, direct URLs and long IDs from task titles."""
    cleaned = CLEAN_URL.sub("[链接]", redact_media_markup(text))
    cleaned = CLEAN_EMAIL.sub("[邮箱]", cleaned)
    cleaned = CLEAN_PHONE.sub("[电话]", cleaned)
    cleaned = CLEAN_LONG_ID.sub("[编号]", cleaned)
    return contract_text(cleaned, max_units)

def _event_action(text: str) -> str:
    if re.search(
        r"(?:不要|请勿|禁止|未|并未|没有|无需|不必|不用|不再)\s*"
        r"(?:取消|作废|撤销|延期|推迟|延后|顺延|改期|改到|调整|更正|修正|纠正)",
        text,
    ):
        return "create"
    if CORRECTION_ACTION.search(text) or SUPPLEMENT_ACTION.search(text):
        return "correct"
    if RESCHEDULE_ACTION.search(text):
        return "reschedule"
    if CANCEL_ACTION.search(text):
        return "cancel"
    return "create"

def _non_actionable_personal_message(text: str, action: str = "create") -> bool:
    # Keep instructions even when an announcement quotes a question or past work.
    directive = re.search(
        r"(?:请(?!允许|问|老师|您|你(?!们)|帮)|务必|必须|记得|要求|需要)[^。！？!?；;\n]{0,24}"
        r"(?:提交|上交|补交|上传|完成|报名|参加|参与|填写|交齐)"
        r"|(?:^|[，,。；;：:\n])\s*(?:大家|同学们|全体|所有人|各位|你们)"
        r"[^。！？!?；;\n]{0,24}(?:提交|上交|补交|上传|完成|报名|参加|参与|填写|交齐)", text)
    if directive:
        return False
    completed = re.search(
        r"(?:我|本人)[^。！？!?；;\n]{0,12}(?:已经|已|早就|刚刚)"
        r"[^。！？!?；;\n]{0,8}(?:完成|提交|交了|交过|做完|写完)", text)
    request = re.search(
        r"(?:能不能|能否|可不可以|可否)[^。！？!?；;\n]{0,12}"
        r"(?:晚|迟|补|延期|延迟)[^。！？!?；;\n]{0,12}(?:交|提交|作业|报告)"
        r"|"
        r"(?:能不能|能否|能|可不可以|可以|可否)[^。！？!?；;\n]{0,12}"
        r"(?:晚|迟|补|延期|延迟)[^。！？!?；;\n]{0,12}"
        r"(?:交|提交|作业|报告)[^。！？!?；;\n]{0,8}(?:吗|么|嘛|[?？])", text)
    question = re.search(
        r"(?:作业|报告|考试|报名)[^。！？!?；;\n]{0,16}(?:怎么|如何|何时|什么时候|哪里|在哪)"
        r"|(?:怎么|如何|何时|什么时候|哪里|在哪)[^。！？!?；;\n]{0,16}(?:提交|交作业|考试|报名)", text)
    explanation = re.search(r"见附件|见群公告|见通知|方法如下|流程如下|说明如下", text)
    return bool((completed and action == "create") or request or (question and not explanation))

def classify(text: str, sent_ts: int, rules: dict | None = None) -> dict | None:
    # Deterministic local rules only; all new text is read before this filter.
    if not isinstance(text, str) or not text.strip():
        return None
    if IGNORE_TASK_WORDS.search(text) and not re.search(r"另请|还需|仍需|尚未|未交|补交|重新提交", text):
        return None
    rules = rules if isinstance(rules, dict) else {}
    action = _event_action(text)
    meeting_announcement = bool(MEETING_ANNOUNCEMENT.search(text))
    meeting_followup = (action == "create" and not meeting_announcement
                        and bool(MEETING_KIND.search(text) and MEETING_PREPARATION.search(text))
                        and not SEPARATE_DEADLINE.search(text))
    if meeting_followup:
        action = "correct"
    if _non_actionable_personal_message(text, action):
        return None
    folded = text.casefold()
    ignore_phrases = rules.get("ignorePhrases", [])
    if action == "create" and any(
        isinstance(phrase, str) and phrase.casefold() in folded for phrase in ignore_phrases
    ):
        return None
    if action == "create" and re.search(r"拟推荐(?:人选|名单).{0,18}公示", text[:120]) and not re.search(
        r"(?:请|须|务必)[^，。\n]{0,25}(?:提交|反馈|联系|填写|确认)|如有异议", text
    ):
        return None
    practice_notice = bool(re.search(r"(?:布置|发布)[^，。\n]{0,20}练习题", text))
    if re.search(r"征稿", text) and re.search(r"投稿(?:截止|时间|方式|地址)|请[^。\n]{0,18}投稿", text):
        kind = "activity"
    elif "报名截止" in text and re.search(r"朋辈课堂|辅导课|讲座|分享会", text):
        kind = "signup"
    elif re.search(r"大赛|竞赛|比赛", text) and re.search(r"作品提交|作品征集", text):
        kind = "activity"
    elif (meeting_announcement and not SEPARATE_DEADLINE.search(text)) or meeting_followup:
        kind = "activity"
    elif practice_notice:
        kind = "homework"
    elif re.search(r"(?:请|要求|务必)[^。\n]{0,12}(?:寝室长|宿舍长)[^。\n]{0,26}"
                   r"(?:上报|报备|汇报|反馈|接龙|核对|统计|提交)", text):
        kind = "activity"
    else:
        kind = next((name for name, pattern in TASK_RULES if pattern.search(text)), None)
    custom_rules = (
        ("homework", rules.get("extraHomework", [])),
        ("exam", rules.get("extraExam", [])),
        ("signup", rules.get("extraSignup", [])),
        ("activity", rules.get("extraActivity", [])),
    )
    if kind is None:
        kind = next((name for name, words in custom_rules
                     if any(isinstance(word, str) and word.casefold() in folded for word in words)), None)
    short_update = False
    if kind is None:
        if action in ("reschedule", "cancel", "correct") or SUPPLEMENT_ACTION.search(text):
            kind = "update"
            short_update = True
            if action == "create":
                action = "correct"
        else:
            return None
    cleaned = redact_message(text)
    if len(cleaned) < (2 if short_update else 4):
        return None
    deadline = ({"precision": "unknown"} if practice_notice and "每周" in text
                and not re.search(r"截止|截至|最迟|之前|以前|\d[点时：:]", text)
                else due_date(text, sent_ts))
    if meeting_followup:
        # The referenced meeting's time is not a deadline for the reminder.
        deadline = {"precision": "unknown"}
    # A reminder with competing deadlines or exceptions needs human interpretation.
    dates = set(re.findall(r"(?:周|星期)[一二三四五六日天]|今天|明天|后天|\d{1,2}月\d{1,2}日", text))
    clocks = set(re.findall(r"\d{1,2}[:：]\d{2}|[零一二两三四五六七八九十0-9]{1,3}点(?:半|\d{1,2}分)?", text))
    ambiguous = (len(dates) > 1 or len(clocks) > 1 or len(re.findall(r"(?:上午|下午|晚上|中午|早上)", text)) > 1 or
                 bool(re.search(r"暂定|待定|另行通知|以最终|暂缓|已收齐|除.{1,16}外|[？?]", text)))
    manual = ambiguous or (practice_notice and deadline["precision"] == "unknown") or short_update
    manual = manual or meeting_followup or (
        meeting_announcement and kind == "activity" and not deadline.get("time"))
    return {
        "kind": kind,
        "action": action,
        "title": contract_text(cleaned, 120),
        "deadline": deadline,
        "links": extract_https_links(text),
        **({"manualReview": True} if manual else {}),
    }
