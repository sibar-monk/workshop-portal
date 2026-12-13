// A print-friendly passport uses the browser's native print dialog.
document.querySelectorAll('[data-print]').forEach(button => {
    button.addEventListener('click', () => window.print());
});

// Immediate phone-format feedback. Django independently validates every POST.
const phone = document.querySelector('[data-phone-pattern]');
if (phone) {
    const pattern = new RegExp('^(?:' + phone.dataset.phonePattern + ')$');
    const warning = document.createElement('span');
    warning.id = 'phone-format-warning';
    warning.className = 'phone-warning';
    warning.setAttribute('aria-live', 'polite');
    warning.hidden = true;
    phone.insertAdjacentElement('afterend', warning);
    phone.setAttribute('aria-describedby',
        [phone.getAttribute('aria-describedby'), warning.id].filter(Boolean).join(' '));
    function checkPhone() {
        const value = phone.value.trim();
        const digits = value.replace(/[^0-9]/g, '').length;
        const valid = pattern.test(value) && digits >= 7 && digits <= 15;
        warning.textContent = valid ? '' : phone.dataset.phoneError;
        warning.hidden = valid;
        if (valid) phone.removeAttribute('aria-invalid');
        else phone.setAttribute('aria-invalid', 'true');
        return valid;
    }
    phone.addEventListener('input', checkPhone);
    phone.addEventListener('blur', checkPhone);
    phone.form.addEventListener('submit', event => {
        if (!checkPhone()) {
            event.preventDefault();
            phone.focus();
        }
    });
}
