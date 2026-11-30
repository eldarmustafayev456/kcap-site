'use strict';
// KCAP intake v0.1. Production transport is OFF unless explicitly enabled at build time.
(() => {
  const translations = {
    en: {required:'Please fill in the required fields.', url:'Use a valid http:// or https:// link.', permission:'Confirm publication permission or remove the buyer contact.', noBuyer:'Provide a buyer email or clear the publication permission.', preview:'Fields checked locally. Nothing has been sent or registered.', sending:'Sending…', failed:'Receipt could not be confirmed. Your inputs are retained. Retry unchanged to reuse the same submission key, or contact KCAP.', limited:'Too many attempts. Please wait and retry unchanged.', invalid:'The server rejected the submitted data. Please check the fields or contact KCAP.', conflict:'This submission key conflicts with another record. Contact KCAP before resubmitting.', accepted:'Enquiry accepted. Reference: ', unavailable:'Intake is not configured. Nothing has been sent.'},
    ko: {required:'필수 항목을 입력해 주세요.', url:'유효한 http:// 또는 https:// 링크를 입력해 주세요.', permission:'연락처 공개에 동의하거나 구매자 연락처를 삭제해 주세요.', noBuyer:'구매자 이메일을 입력하거나 공개 동의를 해제해 주세요.', preview:'입력 내용을 확인했습니다. 전송 또는 등록되지 않았습니다.', sending:'전송 중…', failed:'접수를 확인할 수 없습니다. 입력 내용은 유지됩니다. 같은 제출 키로 재시도하려면 내용을 변경하지 말거나 KCAP에 문의하세요.', limited:'요청이 너무 많습니다. 잠시 후 같은 내용으로 재시도하세요.', invalid:'서버가 제출 정보를 거부했습니다. 입력 내용을 확인하거나 KCAP에 문의하세요.', conflict:'제출 키가 다른 기록과 충돌합니다. 재제출 전 KCAP에 문의하세요.', accepted:'문의가 접수되었습니다. 참조 번호: ', unavailable:'접수 시스템이 연결되지 않았습니다. 전송되지 않았습니다.'},
    ru: {required:'Заполните обязательные поля.', url:'Введите действительную ссылку http:// или https://.', permission:'Разрешите публикацию либо удалите контакт для покупателей.', noBuyer:'Укажите почту для покупателей либо снимите согласие на публикацию.', preview:'Поля проверены локально. Ничего не отправлено и не зарегистрировано.', sending:'Отправляем…', failed:'Приём не подтверждён. Данные сохранены в форме. Повторите без изменений с тем же ключом отправки либо свяжитесь с KCAP.', limited:'Слишком много попыток. Подождите и повторите без изменений.', invalid:'Сервер отклонил данные. Проверьте поля или свяжитесь с KCAP.', conflict:'Ключ отправки конфликтует с другой записью. Свяжитесь с KCAP до повторной отправки.', accepted:'Заявка принята. Номер: ', unavailable:'Приём заявок не настроен. Ничего не отправлено.'}
  };
  const allowed = new Set(['project_interest','showroom_offer','business_landing']);
  const referencePattern = /^KCAP-R-\d{4}-\d{4,12}$/;
  function validHttpUrl(value) {
    if (!value) return true;
    try {
      const parsed = new URL(value);
      return ['http:','https:'].includes(parsed.protocol) && !!parsed.hostname &&
        !parsed.username && !parsed.password && !/\s/.test(value);
    } catch (_) { return false; }
  }
  for (const form of document.querySelectorAll('form[data-intake]')) {
    const kind = form.dataset.intake, lang = form.dataset.language, c = translations[lang];
    const status = form.querySelector('[role=status]'), button = form.querySelector('button[type=submit]');
    if (!allowed.has(kind) || !c || !status || !button) continue;
    let busy = false, accepted = false, attempt = null;
    const setStatus = (message,state) => {status.textContent = message; status.dataset.state = state;};
    const clearCustom = () => {for (const el of form.elements) if (el.setCustomValidity) el.setCustomValidity('');};
    form.addEventListener('input', clearCustom);
    form.addEventListener('change', clearCustom);
    form.addEventListener('invalid', () => setStatus(c.required,'error'), true);
    function payload() {
      const data = new FormData(form);
      const get = name => String(data.get(name) || '').trim();
      const checked = name => data.has(name);
      const result = {schema_version:'0.1', request_type:kind, language:lang,
        company_name:get('company_name'), company_country:get('company_country'),
        contact_name:get('contact_name'), contact_email:get('contact_email'),
        company_website:get('company_website'), website:get('website'),
        consent:{accepted:checked('privacy_consent'), version:form.dataset.consentVersion || ''}};
      if (kind === 'project_interest') Object.assign(result,{project_id:get('project_id'), project_title:get('project_title'), message:get('message')});
      if (kind === 'showroom_offer') Object.assign(result,{offer_type:get('offer_type'),category:get('category'),offer_name:get('offer_name'),
        offer_description:get('offer_description'),offer_url:get('offer_url'),buyer_email:get('buyer_email'),
        buyer_contact_publication_consent:checked('buyer_contact_publication_consent')});
      if (kind === 'business_landing') Object.assign(result,{service_mode:get('service_mode'),message:get('message')});
      return result;
    }
    function validate(data) {
      clearCustom();
      const fail = (name, message) => {const el=form.elements.namedItem(name); el.setCustomValidity(message); form.reportValidity(); setStatus(message,'error'); return false;};
      for (const el of form.querySelectorAll('input[required]:not([type=checkbox]), textarea[required]')) {
        if (!el.value.trim()) return fail(el.name,c.required);
      }
      for (const key of ['company_website','offer_url']) if (data[key] && !validHttpUrl(data[key])) return fail(key,c.url);
      if (kind==='showroom_offer') {
        if (data.buyer_email && !data.buyer_contact_publication_consent) return fail('buyer_contact_publication_consent',c.permission);
        if (!data.buyer_email && data.buyer_contact_publication_consent) return fail('buyer_email',c.noBuyer);
      }
      if (data.website) {setStatus(c.invalid,'error'); return false;}
      return form.reportValidity();
    }
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (busy || accepted) return;
      const data = payload();
      if (!validate(data)) return;
      const endpoint = form.dataset.endpoint;
      if (!endpoint || !form.dataset.consentVersion) {setStatus(c.preview,'preview'); return;}
      let parsed;
      try {parsed=new URL(endpoint);} catch (_) {setStatus(c.unavailable,'error');return;}
      if (parsed.href!=='https://forms.koreacentralasia.com/intake.php' || !data.consent.accepted || !crypto.randomUUID) {
        setStatus(c.unavailable,'error');return;
      }
      const fingerprint = JSON.stringify(data);
      if (!attempt || attempt.fingerprint!==fingerprint) attempt={fingerprint,key:crypto.randomUUID()};
      const key=attempt.key;
      busy=true; button.disabled=true; form.setAttribute('aria-busy','true'); setStatus(c.sending,'busy');
      const controller = new AbortController(), timer = setTimeout(()=>controller.abort(),15000);
      try {
        const response=await fetch(parsed.href,{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({...data,idempotency_key:key}),signal:controller.signal});
        const result=await response.json().catch(()=>null);
        if ([200,202].includes(response.status) && result && result.ok===true &&
            result.schema_version==='0.1' && result.status==='accepted' &&
            result.idempotency_key===key && typeof result.request_id==='string' &&
            referencePattern.test(result.request_id)) {
          accepted=true; setStatus(c.accepted+result.request_id,'accepted');
          for (const el of form.elements) el.disabled=true;
        } else {
          setStatus(response.status===429?c.limited:response.status===422?c.invalid:response.status===409?c.conflict:c.failed,'error');
        }
      } catch (_) {setStatus(c.failed,'error');}
      finally {clearTimeout(timer);busy=false;if(!accepted)button.disabled=false;form.removeAttribute('aria-busy');}
    });
    button.disabled=false;
  }
})();
