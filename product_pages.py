"""KCAP product presentation, v0.2. Demo listings are preview-only."""
from html import escape

def e(value): return escape(str(value),quote=True)
def tr(value,lang): return value[("en","ko","ru").index(lang)]
C = {
 "showroom_head": ("Discover Korean products & solutions","한국의 제품과 솔루션을 만나보세요","Корейские продукты и решения"),
 "showroom_intro": ("Explore products, technologies and services for businesses in Central Asia. The catalogue brings together approved offers from Korean suppliers.","중앙아시아 기업을 위한 제품, 기술, 서비스를 살펴보세요. 카탈로그에는 검토를 거쳐 승인된 한국 공급사의 제안이 소개됩니다.","Изучайте товары, технологии и услуги для бизнеса в Центральной Азии. В каталоге представлены предложения корейских поставщиков, прошедшие модерацию."),
 "example": ("Preview example","미리보기 예시","Пример для preview"),
 "sample_notice": ("Illustrative catalogue only. These examples do not represent actual suppliers, available products or commercial offers.","카탈로그 구성 예시입니다. 실제 공급사, 판매 가능한 제품 또는 상업적 제안을 나타내지 않습니다.","Примеры показывают устройство каталога. Это не реальные поставщики, доступные товары или коммерческие предложения."),
 "all": ("All","전체","Все"),
 "product": ("Products","제품","Товары"),
 "technology": ("Technologies","기술","Технологии"),
 "service": ("Services","서비스","Услуги"),
 "product_one": ("Product","제품","Товар"),
 "technology_one": ("Technology","기술","Технология"),
 "service_one": ("Service","서비스","Услуга"),
 "other": ("Other","기타","Другое"),
 "category": ("Category","분류","Категория"),
 "search": ("Search the catalogue","카탈로그 검색","Поиск по каталогу"),
 "search_hint": ("Search by name or description","이름 또는 설명으로 검색","Название или описание"),
 "all_categories": ("All categories","모든 분류","Все категории"),
 "count": ("Results","검색 결과","Найдено"),
 "none": ("No results. Change the search or filters.","검색 결과가 없습니다. 검색어나 필터를 변경해 주세요.","Ничего не найдено. Измените запрос или фильтры."),
 "empty": ("Approved offers will appear here as the catalogue develops.","카탈로그가 확대되면 승인된 제안이 여기에 표시됩니다.","Здесь будут появляться предложения, прошедшие модерацию."),
 "detail": ("View details","상세 보기","Подробнее"),
 "back": ("Back to Showroom","쇼룸으로 돌아가기","Назад в Showroom"),
 "supplier_head": ("Are you a Korean supplier?","한국 공급사이신가요?","Вы корейский поставщик?"),
 "supplier_intro": ("Introduce your product, technology or service. KCAP reviews each submission before publication; once published, buyers contact the supplier directly.","제품, 기술 또는 서비스를 소개해 주세요. KCAP은 공개 전에 각 제안을 검토합니다. 공개 후 구매자는 공급사에 직접 연락합니다.","Представьте товар, технологию или услугу. KCAP проверяет каждое предложение перед публикацией; после публикации покупатели связываются с поставщиком напрямую."),
 "supplier_cta": ("Submit Your Offer","제안 등록","Подать предложение"),
 "demo_contact": ("Supplier contact and external offer link will appear only on an approved live listing. This preview example has neither.","공급사 연락처와 외부 제안 링크는 승인된 실제 카드에만 표시됩니다. 이 미리보기 예시에는 해당 정보가 없습니다.","Контакт поставщика и внешняя ссылка появятся только у одобренного реального предложения. В демонстрационном примере их нет."),
 "landing_head": ("Your local business support in Central Asia","중앙아시아 현지 비즈니스 지원","Локальная поддержка бизнеса в Центральной Азии"),
 "landing_intro": ("KCAP helps Korean companies assess opportunities, establish business contacts and coordinate selected tasks on the ground before committing to a dedicated local structure.","KCAP은 한국 기업이 별도의 현지 조직을 구축하기 전에 사업 기회를 검토하고 비즈니스 관계를 형성하며 현지 업무를 조율하도록 지원합니다.","KCAP помогает корейским компаниям изучать возможности, устанавливать деловые контакты и координировать отдельные задачи на местах до создания собственной локальной инфраструктуры."),
 "services": ("Areas of support","지원 분야","Направления поддержки"),
 "formats": ("Two ways to work with KCAP","KCAP과 협력하는 두 가지 방식","Два формата работы с KCAP"),
 "membership": ("Membership","회원제","Членство"),
 "membership_desc": ("Ongoing engagement, relevant market information and access to platform opportunities within the agreed membership package.","합의된 회원제 서비스 범위 내에서 지속적인 소통, 관련 시장 정보 및 플랫폼 기회를 제공합니다.","Регулярное взаимодействие, релевантная рыночная информация и доступ к возможностям платформы в рамках согласованного пакета."),
 "individual": ("Individual Services","개별 서비스","Индивидуальные услуги"),
 "individual_desc": ("Support for a specific business task, with scope, deliverables and terms agreed in an individual commercial proposal.","특정 비즈니스 과제에 대한 지원으로, 개별 제안서를 통해 범위, 결과물 및 조건을 합의합니다.","Решение конкретной бизнес-задачи: объём, результат и условия согласовываются в индивидуальном коммерческом предложении."),
 "scope_note": ("The available services are not all automatically included in membership. Actual scope and deliverables are agreed in advance. KCAP does not guarantee access to contracts, counterparties or approvals.","제공 가능한 모든 서비스가 회원제에 자동으로 포함되는 것은 아닙니다. 실제 지원 범위와 결과물은 사전에 합의합니다. KCAP은 계약, 거래 상대방 또는 인허가를 보장하지 않습니다.","Не все доступные услуги автоматически включены в членство. Объём поддержки и результаты согласовываются заранее. KCAP не гарантирует получение контрактов, доступ к контрагентам или получение разрешений."),
 "landing_cta": ("Discuss your needs","필요한 지원 문의","Обсудить вашу задачу"),
}
def t(key,lang): return tr(C[key],lang)

# No real company name, contacts, commercial claims, or stock photos.
DEMOS = (
 {"slug":"demo-industrial-pumps","type":"product","category":"industry","icon":"pump","title":("Industrial Pumps","산업용 펌프","Промышленные насосы"),"short":("Example of a product listing for industrial fluid handling.","산업용 유체 이송 제품 카드 예시입니다.","Пример карточки продукции для перекачки жидкостей."),"description":("A real listing could describe pump types, application conditions, technical parameters and a link to the supplier's catalogue. Exact specifications would be supplied and approved separately.","실제 카드에는 펌프 유형, 적용 조건, 기술 사양 및 공급사 카탈로그 링크가 포함될 수 있습니다. 구체적인 사양은 별도로 제공하고 검토합니다.","В реальном предложении можно указать типы насосов, условия применения, технические характеристики и ссылку на каталог поставщика. Конкретные параметры предоставляются и проверяются отдельно.")},
 {"slug":"demo-water-treatment","type":"technology","category":"environment","icon":"water","title":("Water Treatment Systems","수처리 시스템","Системы водоподготовки"),"short":("Example of a technology listing for water treatment.","수처리 기술 카드 예시입니다.","Пример карточки технологии водоподготовки."),"description":("A real offer could outline the treatment process, types of water, intended applications, capacity and installation requirements. This example illustrates a technology profile rather than a specific system.","실제 제안에는 처리 공정, 대상 수질, 용도, 처리 용량 및 설치 요건이 포함될 수 있습니다. 이 예시는 특정 시스템이 아닌 기술 소개 형식입니다.","Реальное предложение может описывать процесс очистки, типы воды, назначение, производительность и требования к установке. Здесь показан формат технологического профиля, а не конкретная система.")},
 {"slug":"demo-household-chemicals","type":"product","category":"industry","icon":"chem","title":("Household Chemicals","생활화학제품","Бытовая химия"),"short":("Example of a product category for cleaning and household care.","세정 및 생활 관리용 제품 카드 예시입니다.","Пример карточки средств для уборки и бытового ухода."),"description":("A real listing could include product range, packaging, use cases, documentation and distributor enquiry details. No brand or specific product is advertised in this example.","실제 카드에는 제품군, 포장, 용도, 관련 문서 및 유통 문의 정보가 포함될 수 있습니다. 이 예시는 특정 브랜드나 제품의 광고가 아닙니다.","Реальная карточка может содержать ассортимент, упаковку, области применения, документацию и контакт для дистрибьюторов. Пример не рекламирует конкретный бренд или товар.")},
 {"slug":"demo-engineering-design","type":"service","category":"institutional","icon":"design","title":("Engineering & Design","엔지니어링 및 설계","Инжиниринг и проектирование"),"short":("Example of a professional service listing for infrastructure.","인프라 분야 전문 서비스 카드 예시입니다.","Пример карточки профессиональных услуг в инфраструктуре."),"description":("A real service profile could describe technical disciplines, relevant experience, geographic coverage and a way to contact the service provider. No engineering firm or mandate is implied here.","실제 서비스 카드에는 전문 기술 분야, 관련 경험, 활동 지역 및 문의 방법이 포함될 수 있습니다. 이 예시는 특정 기업이나 수임 계약을 의미하지 않습니다.","Реальный профиль услуги может описывать технические дисциплины, профильный опыт, географию работы и способ связи с исполнителем. Здесь не подразумевается конкретная компания или поручение.")},
)
SERVICES=(
 (("Market Intelligence","시장 정보","Рыночная аналитика"),("Relevant market, sector and project signals to help companies identify and monitor opportunities.","기업이 사업 기회를 파악하고 모니터링할 수 있도록 관련 시장, 산업 및 프로젝트 정보를 제공합니다.","Релевантная информация о рынках, отраслях и проектах для выявления и мониторинга возможностей.")),
 (("Market Research","시장 조사","Исследования рынка"),("Tailored assessment of market conditions, competitors and potential routes to market.","시장 상황, 경쟁사 및 시장 진출 경로에 대한 맞춤형 조사입니다.","Индивидуальная оценка рыночной среды, конкурентов и возможных вариантов выхода на рынок.")),
 (("Business Matchmaking","비즈니스 매칭","Поиск деловых партнёров"),("Identification of potential partners, distributors and customers; facilitation of relevant business introductions.","잠재 파트너, 유통사 및 고객을 파악하고 관련 비즈니스 연결을 지원합니다.","Поиск потенциальных партнёров, дистрибьюторов и заказчиков, содействие установлению деловых контактов.")),
 (("Business Missions & Meetings","비즈니스 방문 및 미팅","Деловые визиты и встречи"),("Preparation of business visits, scheduling of agreed meetings and local coordination.","비즈니스 방문 준비, 합의된 미팅 일정 조율 및 현지 지원을 제공합니다.","Подготовка деловых визитов, организация согласованных встреч и локальная координация.")),
 (("Market Entry Support","시장 진출 지원","Поддержка выхода на рынок"),("Guidance on market-entry conditions and local presence, including coordination with qualified providers for company registration when appropriate.","시장 진출 조건 및 현지 거점 관련 안내를 제공하며, 필요한 경우 법인 등록을 위해 자격을 갖춘 전문 기관과의 협력을 조율합니다.","Содействие в изучении условий входа и организации локального присутствия, включая координацию с профильными специалистами по регистрации компании при необходимости.")),
 (("Local Business & Project Support","현지 비즈니스 및 프로젝트 지원","Локальное бизнес- и проектное сопровождение"),("Representation of agreed business interests, coordination of interactions and support for selected local tasks and projects under an agreed mandate.","합의된 위임 범위 내에서 기업의 이해관계를 대변하고 업무 조율 및 현지 과제와 프로젝트를 지원합니다.","Представление интересов по согласованному поручению, координация взаимодействия и сопровождение отдельных локальных задач и проектов.")),
)
# Original geometric line diagrams: intentionally illustrative, never depicted as actual products.
ICONS={
 "pump": '<circle cx="96" cy="86" r="34"/><circle cx="96" cy="86" r="10"/><path d="M62 86H32V65h30m34-13V31h56v22h-37m15 33h50v35h-50m-66-10-13 34h91l-14-34M35 145h120"/>',
 "water": '<rect x="41" y="36" width="43" height="98" rx="17"/><rect x="108" y="36" width="43" height="98" rx="17"/><path d="M62 36V23h68v13M62 134v15h68v-15M45 84h35m32 0h35M84 65h24m-24 37h24M30 149h132"/>',
 "chem": '<path d="M48 57h38l9 22v64H39V79zm9-24h20v24H57zm60 35h31l7 16v59h-45V84zm6-25h19v25h-19zm-77 69h41m26 0h39M51 92h33m32 4h33"/>',
 "design": '<rect x="34" y="32" width="124" height="112" rx="3"/><path d="M51 51h89v74H51zm0 33h89M91 51v74m0-41 49 41M62 64h16m26 49h22M34 144l-12 12m136-12 12 12"/>',
}
def illustration(icon):
    return '<div class="showroom-visual" aria-hidden="true"><svg viewBox="0 0 192 180" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" focusable="false">'+ICONS[icon]+'</svg></div>'

def badge(lang): return '<span class="showroom-example" data-demo-badge>'+e(t("example",lang))+'</span>'

def show_header(lang, title, lead):
    return '<section class="page-intro product-intro"><div class="eyebrow">KCAP / SHOWROOM</div><h1>'+e(title)+'</h1><p>'+e(lead)+'</p></section>'

def category_name(sectors,key,lang): return next((s["title"][lang] for s in sectors if s["key"]==key),t("other",lang))
def card(lang,d,sectors,url):
    title=tr(d["title"],lang); short=tr(d["short"],lang); category=category_name(sectors,d["category"],lang)
    return ('<article class="showroom-card" data-demo-listing data-type="'+e(d["type"])+'" data-category="'+e(d["category"])+'" data-search="'+e(" ".join((title,short,category,t(d["type"]+"_one",lang))))+'">'
            + illustration(d["icon"])+'<div class="showroom-card-body">'+badge(lang)
            +'<div class="showroom-meta">'+e(category)+' · '+e(t(d["type"]+"_one",lang))+'</div>'
            +'<h3>'+e(title)+'</h3><p>'+e(short)+'</p><a class="text-link" href="'+e(url(lang,"showroom/"+d["slug"]))+'" aria-label="'+e(t("detail",lang)+" — "+title)+'">'+e(t("detail",lang))+' ↗</a></div></article>')

def showroom(lang,sectors,url,public):
    items=() if public else DEMOS
    options='<option value="all">'+e(t("all_categories",lang))+'</option>'+''.join('<option value="'+e(s["key"])+'">'+e(s["title"][lang])+'</option>' for s in sectors)+'<option value="other">'+e(t("other",lang))+'</option>'
    buttons=''.join('<button type="button" data-showroom-type="'+k+'" aria-pressed="'+("true" if k=="all" else "false")+'">'+e(t(k,lang))+'</button>' for k in ("all","product","technology","service"))
    filters=('<div class="showroom-filters" data-showroom-filters><div class="showroom-types" role="group" aria-label="'+e(t("category",lang))+'">'+buttons+'</div>'
        '<div class="showroom-search-grid"><label>'+e(t("search",lang))+'<input type="search" data-showroom-search placeholder="'+e(t("search_hint",lang))+'"></label>'
        '<label>'+e(t("category",lang))+'<select data-showroom-category>'+options+'</select></label></div></div>')
    if items:
        listing='<p class="showroom-notice" data-demo-notice>'+e(t("sample_notice",lang))+'</p>'+filters+'<p class="showroom-count" data-showroom-count data-label="'+e(t("count",lang))+'" aria-live="polite">'+e(t("count",lang))+': '+str(len(items))+'</p><div class="showroom-grid">'+''.join(card(lang,d,sectors,url) for d in items)+'</div><p data-showroom-empty class="showroom-empty" hidden>'+e(t("none",lang))+'</p>'
    else:
        listing='<p class="showroom-empty" data-catalogue-empty>'+e(t("empty",lang))+'</p>'
    supplier='<section class="section showroom-supplier"><h2>'+e(t("supplier_head",lang))+'</h2><p>'+e(t("supplier_intro",lang))+'</p><a class="action" href="#showroom-offer">'+e(t("supplier_cta",lang))+' ↗</a></section>'
    return show_header(lang,t("showroom_head",lang),t("showroom_intro",lang))+'<section class="section showroom-catalogue" data-showroom-catalogue>'+listing+'</section>'+supplier

def showroom_detail(lang,d,sectors,url):
    title=tr(d["title"],lang); category=category_name(sectors,d["category"],lang)
    return ('<section class="page-intro product-intro"><a class="text-link" href="'+e(url(lang,"showroom"))+'">'+e(t("back",lang))+'</a>'
            '<div class="eyebrow">KCAP / SHOWROOM</div><h1>'+e(title)+'</h1><p>'+e(tr(d["short"],lang))+'</p></section>'
            '<section class="section showroom-detail" data-demo-detail>'+illustration(d["icon"])+'<article>'+badge(lang)
            +'<p class="showroom-meta">'+e(category)+' · '+e(t(d["type"]+"_one",lang))+'</p><p>'+e(tr(d["description"],lang))+'</p><p class="showroom-notice">'+e(t("demo_contact",lang))+'</p></article></section>')

def landing(lang):
    head='<section class="page-intro product-intro"><div class="eyebrow">KCAP / BUSINESS LANDING</div><h1>'+e(t("landing_head",lang))+'</h1><p>'+e(t("landing_intro",lang))+'</p></section>'
    services='<section class="section landing-services"><h2>'+e(t("services",lang))+'</h2><div class="landing-service-grid">'+''.join('<article class="landing-service" data-landing-service><span class="eyebrow">0'+str(i+1)+'</span><h3>'+e(tr(n,lang))+'</h3><p>'+e(tr(d,lang))+'</p></article>' for i,(n,d) in enumerate(SERVICES))+'</div></section>'
    formats='<section class="section landing-formats"><h2>'+e(t("formats",lang))+'</h2><div class="landing-format-grid">'+''.join('<article data-landing-format><h3>'+e(t(k,lang))+'</h3><p>'+e(t(k+"_desc",lang))+'</p></article>' for k in ("membership","individual"))+'</div><p class="landing-scope">'+e(t("scope_note",lang))+'</p><a class="action" href="#business-landing">'+e(t("landing_cta",lang))+' ↗</a></section>'
    return head+services+formats
