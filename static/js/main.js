/**
 * Comilla University Library Client Logic
 * Handles Dynamic Badges and UI Interactions
 */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Auto-dismiss alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(alert => {
        setTimeout(() => {
            try {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            } catch(e) {}
        }, 5000);
    });

    // 2. Dynamic width initialization for elements with data-width attribute
    document.querySelectorAll('[data-width]').forEach(el => {
        el.style.width = el.getAttribute('data-width') + '%';
    });
});
