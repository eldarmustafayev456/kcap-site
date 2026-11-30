"""KCAP intake forms, v0.1. No transport enabled without explicit release gates."""
from html import escape
from urllib.parse import urlsplit

def e(v): return escape(str(v), quote=True)

# EN, KO, RU. Keep the contract and translations independent of the legacy Contact form.
COPY = {
 "project_interest": ("Express interest", "프로젝트 관심 등록", "Выразить интерес"),
 "showroom_offer": ("Submit an offer", "상품·서비스 제안 등록", "Разместить предложение"),
 "business_landing": ("Business Landing enquiry", "비즈니스 랜딩 문의", "Заявка Business Landing"),
 "company": ("Company and contact", "기업 및 담당자 정보", "Компания и контакт"),
 "company_name": ("Legal company name", "법인명", "Юридическое название компании"),
 "company_country": ("Country of registration", "등록 국가", "Страна регистрации"),
 "company_website": ("Company website (optional)", "기업 웹사이트 (선택)", "Сайт компании (необязательно)"),
 "contact_name": ("Contact person", "담당자 이름", "Контактное лицо"),
 "contact_email": ("Work email", "업무 이메일", "Рабочая почта"),
 "project": ("Selected project", "선택한 프로젝트", "Выбранный проект"),
 "project_message": ("Briefly describe your interest", "관심 내용 간단히 설명", "Кратко опишите ваш интерес"),
 "offer": ("Offer details", "제안 정보", "Данные предложения"),
 "offer_type": ("Type", "유형", "Тип предложения"),
 "category": ("Category", "분류", "Категория"),
 "offer_name": ("Name of product, technology or service", "제품·기술·서비스명", "Название товара, технологии или услуги"),
 "offer_description": ("Short description", "간단한 설명", "Краткое описание"),
 "offer_url": ("Product or service link", "제품·서비스 링크", "Ссылка на товар или услугу"),
 "buyer_email": ("Supplier email for buyers (optional)", "구매자 문의용 공급사 이메일 (선택)", "Почта поставщика для покупателей (необязательно)"),
 "buyer_permission": ("I authorize KCAP to publish this contact if the offer is approved.", "제안이 승인될 경우 이 연락처를 공개하는 데 동의합니다.", "Разрешаю KCAP опубликовать этот контакт при одобрении предложения."),
 "product": ("Product", "제품", "Товар"),
 "technology": ("Technology", "기술", "Технология"),
 "service": ("Service", "서비스", "Услуга"),
 "other": ("Other", "기타", "Другое"),
 "choose": ("Select an option", "선택해 주세요", "Выберите вариант"),
 "landing": ("Your request", "요청 사항", "Ваша задача"),
 "service_mode": ("What are you interested in?", "관심 있는 지원 유형", "Что вас интересует?"),
 "membership": ("Membership", "회원 가입", "Членство"),
 "one_off": ("One-off service", "일회성 서비스", "Разовая услуга"),
 "landing_message": ("Briefly describe your task", "요청 사항 간단히 설명", "Кратко опишите вашу задачу"),
 "required": ("Fields marked * are required.", "* 표시 항목은 필수입니다.", "Поля со знаком * обязательны."),
 "no_sensitive": ("Do not include confidential materials or personal documents.", "기밀 자료 또는 개인 신분 서류는 입력하지 마세요.", "Не указывайте конфиденциальные материалы или личные документы."),
 "moderation": ("An offer is reviewed before publication. Submission does not publish it. Buyers contact the supplier directly after publication.", "제안은 공개 전에 검토됩니다. 제출만으로 공개되지 않습니다. 공개 후 구매자는 공급사에 직접 문의합니다.", "Предложение проходит модерацию. Подача не означает публикацию. После публикации покупатели обращаются к поставщику напрямую."),
 "landing_note": ("Describe what you need. This is an enquiry, not an order or payment.", "필요한 사항을 알려주세요. 주문이나 결제가 아닌 문의입니다.", "Опишите потребность. Это заявка, а не заказ или оплата."),
 "project_note": ("An enquiry does not create a commitment or grant access to confidential project materials.", "문의만으로 계약 의무나 기밀 프로젝트 자료에 대한 접근 권한이 생기지 않습니다.", "Обращение не создаёт обязательств и не даёт доступа к закрытым материалам проекта."),
 "preview": ("Preview only. The intake service is not connected. Use test data only; nothing will be sent or registered.", "미리보기 전용입니다. 접수 시스템이 연결되지 않았습니다. 테스트 정보만 입력해 주세요. 전송 또는 등록되지 않습니다.", "Только preview. Приём заявок не подключён. Используйте только тестовые данные: ничего не отправляется и не регистрируется."),
 "draft_consent": ("I confirm that I am using test data only (consent field preview).", "테스트 정보만 사용함을 확인합니다 (동의 항목 미리보기).", "Подтверждаю использование только тестовых данных (предпросмотр поля согласия)."),
 "live_consent": ("I consent to processing these data to handle my enquiry in accordance with the privacy notice.", "개인정보 처리방침에 따라 문의 처리를 위한 정보 처리에 동의합니다.", "Согласен на обработку данных для рассмотрения обращения согласно политике конфиденциальности."),
 "privacy": ("Privacy notice", "개인정보 처리방침", "Политика конфиденциальности"),
 "check": ("Check fields (preview)", "입력 확인 (미리보기)", "Проверить поля (preview)"),
 "send": ("Submit enquiry", "문의 제출", "Отправить заявку"),
 "js_required": ("JavaScript is required. You can use the general Contact page instead.", "JavaScript가 필요합니다. 일반 문의 페이지를 이용할 수 있습니다.", "Требуется JavaScript. Можно воспользоваться общей страницей контактов."),
 "contact_fallback": ("General Contact", "일반 문의", "Общие контакты"),
}
def t(k, l): return COPY[k][("en","ko","ru").index(l)]

def field(l, name, label=None, typ="text", limit=200, required=True, full=False, auto=None):
    mark = " *" if required else ""
    attrs = (' required' if required else '') + (f' autocomplete="{e(auto)}"' if auto else '')
    return (f'<label class="{"full" if full else ""}"><span>{e(t(label or name,l)+mark)}</span>'
            f'<input name="{e(name)}" type="{e(typ)}" maxlength="{limit}"{attrs}></label>')

def area(l, name, label, limit=2000):
    return (f'<label class="full"><span>{e(t(label,l))} *</span>'
            f'<textarea name="{e(name)}" required maxlength="{limit}" rows="5"></textarea></label>')

def select(l, name, label, options):
    choices = ''.join(f'<option value="{e(v)}">{e(title)}</option>' for v,title in options)
    return (f'<label><span>{e(t(label,l))} *</span><select name="{e(name)}" required>'
            f'<option value="" selected>{e(t("choose",l))}</option>{choices}</select></label>')

def block(l, key, fields):
    return f'<fieldset><legend>{e(t(key,l))}</legend><div class="form-grid">{fields}</div></fieldset>'

def checkbox(l, name, label, required=False, extra=""):
    return (f'<label class="consent"><input type="checkbox" name="{e(name)}"'
            + (' required' if required else '') + f'><span>{e(t(label,l))}{extra}</span></label>')

def render_intake(l, kind, *, project=None, categories=(), endpoint="", policy_version="", privacy_url="", contact_url=""):
    endpoint_parts = urlsplit(endpoint)
    enabled = bool(policy_version and endpoint_parts.scheme == "https"
                   and endpoint_parts.netloc == "forms.koreacentralasia.com"
                   and endpoint_parts.path == "/intake.php"
                   and not endpoint_parts.query and not endpoint_parts.fragment)
    if not enabled: endpoint, policy_version = "", ""
    company = block(l, "company",
        field(l,"company_name",limit=200,auto="organization") +
        field(l,"company_country",limit=80,auto="country-name") +
        field(l,"contact_name",limit=120,auto="name") +
        field(l,"contact_email",typ="email",limit=254,auto="email") +
        field(l,"company_website",typ="url",limit=500,required=False,full=True,auto="url"))
    content = company
    anchor = kind.replace("_","-")
    if kind == "project_interest":
        if not project: raise ValueError("Published project required")
        content = (f'<div class="intake-project"><strong>{e(t("project",l))}: {e(project["title"][l])}</strong>'
                   f'<p>{e(project["id"])}</p></div>'
                   f'<input type="hidden" name="project_id" value="{e(project["id"])}">'
                   f'<input type="hidden" name="project_title" value="{e(project["title"][l])}">'
                   + company + area(l,"message","project_message"))
        note = "project_note"
    elif kind == "showroom_offer":
        opts = [(s["key"], s["title"][l]) for s in categories] + [("other", t("other",l))]
        content += block(l,"offer",
            select(l,"offer_type","offer_type",[(v,t(v,l)) for v in ("product","technology","service")]) +
            select(l,"category","category",opts) +
            field(l,"offer_name",limit=200,full=True) +
            area(l,"offer_description","offer_description") +
            field(l,"offer_url",typ="url",limit=500,full=True) +
            field(l,"buyer_email",typ="email",limit=254,required=False,full=True) +
            '<div class="full">'+checkbox(l,"buyer_contact_publication_consent","buyer_permission")+'</div>')
        note = "moderation"
    elif kind == "business_landing":
        content += block(l,"landing",
            select(l,"service_mode","service_mode",[(v,t(v,l)) for v in ("membership","one_off")]) +
            area(l,"message","landing_message"))
        note = "landing_note"
    else: raise ValueError("Unknown intake kind")
    notice = '' if enabled else f'<p class="intake-preview">{e(t("preview",l))}</p>'
    consent_link = f' <a class="text-link" href="{e(privacy_url)}">{e(t("privacy",l))}</a>' if enabled else ''
    consent = checkbox(l,"privacy_consent","live_consent" if enabled else "draft_consent",True,consent_link)
    return (f'<section class="section intake-section" id="{anchor}"><h2>{e(t(kind,l))}</h2>'
        f'<p>{e(t(note,l))}</p>{notice}'
        f'<form class="intake-form" method="post" data-intake="{e(kind)}" data-language="{l}" '
        f'data-endpoint="{e(endpoint)}" data-consent-version="{e(policy_version)}">'
        f'<p class="note">{e(t("required",l))}</p>{content}'
        '<div class="spam-trap" aria-hidden="true"><label>Leave empty<input name="website" tabindex="-1" autocomplete="off"></label></div>'
        f'<p class="note">{e(t("no_sensitive",l))}</p>{consent}'
        f'<div class="form-footer"><button class="action" type="submit" disabled>{e(t("send" if enabled else "check",l))}</button></div>'
        '<div class="form-status intake-status" role="status" aria-live="polite"></div>'
        f'<noscript><p>{e(t("js_required",l))}</p></noscript>'
        f'<a class="text-link" href="{e(contact_url)}">{e(t("contact_fallback",l))}</a></form></section>')
