// ========================================
// Hospital Queue Management System
// Client-side JavaScript
// ========================================

document.addEventListener('DOMContentLoaded', () => {
    initFlashMessages();
    initTimeSlots();
    initDateTabs();
    initAutoRefresh();
    initSearch();
});

// ---- Flash Messages Auto-dismiss ----
function initFlashMessages() {
    const flashes = document.querySelectorAll('.flash');
    flashes.forEach(flash => {
        // Auto dismiss after 5 seconds
        setTimeout(() => {
            flash.style.animation = 'slideOut 0.3s ease-out forwards';
            setTimeout(() => flash.remove(), 300);
        }, 5000);

        // Close button
        const closeBtn = flash.querySelector('.flash-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                flash.style.animation = 'slideOut 0.3s ease-out forwards';
                setTimeout(() => flash.remove(), 300);
            });
        }
    });
}

// ---- Time Slot Selection ----
function initTimeSlots() {
    const slots = document.querySelectorAll('.time-slot:not(.taken)');
    const hiddenInput = document.getElementById('selected-time');

    slots.forEach(slot => {
        slot.addEventListener('click', () => {
            slots.forEach(s => s.classList.remove('selected'));
            slot.classList.add('selected');
            if (hiddenInput) {
                hiddenInput.value = slot.dataset.time;
            }
        });
    });
}

// ---- Date Tabs for Booking ----
function initDateTabs() {
    const tabs = document.querySelectorAll('.date-tab');
    const datePanels = document.querySelectorAll('.date-panel');
    const hiddenDate = document.getElementById('selected-date');

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            
            const selectedDate = tab.dataset.date;
            if (hiddenDate) {
                hiddenDate.value = selectedDate;
            }

            datePanels.forEach(panel => {
                panel.style.display = panel.dataset.date === selectedDate ? 'block' : 'none';
            });

            // Reset time selection
            const hiddenTime = document.getElementById('selected-time');
            if (hiddenTime) hiddenTime.value = '';
            document.querySelectorAll('.time-slot').forEach(s => s.classList.remove('selected'));
        });
    });

    // Activate first tab
    if (tabs.length > 0 && !document.querySelector('.date-tab.active')) {
        tabs[0].click();
    }
}

// ---- Auto-refresh for Queue Pages ----
function initAutoRefresh() {
    const autoRefreshEl = document.querySelector('[data-auto-refresh]');
    if (autoRefreshEl) {
        const interval = parseInt(autoRefreshEl.dataset.autoRefresh) || 15000;
        setInterval(() => {
            location.reload();
        }, interval);
    }

    // TV Display API refresh
    const tvDisplay = document.getElementById('tv-queue-display');
    if (tvDisplay) {
        setInterval(async () => {
            try {
                const doctorId = tvDisplay.dataset.doctorId || '';
                const url = `/display/api/queue${doctorId ? '?doctor_id=' + doctorId : ''}`;
                const resp = await fetch(url);
                const data = await resp.json();
                updateTVDisplay(data);
            } catch (e) {
                console.log('Queue update failed, retrying...');
            }
        }, 10000);
    }
}

function updateTVDisplay(data) {
    const currentContainer = document.getElementById('tv-current-content');
    const waitingContainer = document.getElementById('tv-waiting-list');

    if (currentContainer && data.current.length > 0) {
        const c = data.current[0];
        currentContainer.innerHTML = `
            <div class="now-serving">Now Serving</div>
            <div class="current-token">${c.token_number}</div>
            <div class="current-patient">${c.patient_name}</div>
            <div class="current-doctor">${c.doctor_name} — ${c.department}</div>
        `;
    } else if (currentContainer) {
        currentContainer.innerHTML = `
            <div class="now-serving">Waiting</div>
            <div class="current-token" style="font-size: 2rem;">No Active Patient</div>
        `;
    }

    if (waitingContainer) {
        waitingContainer.innerHTML = data.waiting.map(w => `
            <div class="tv-waiting-item">
                <div class="token">${w.token_number}</div>
                <div class="name">${w.doctor_name}</div>
            </div>
        `).join('');
    }
}

// ---- Search Filter ----
function initSearch() {
    const searchInput = document.getElementById('doctor-search');
    if (searchInput) {
        searchInput.addEventListener('input', (e) => {
            const query = e.target.value.toLowerCase();
            const cards = document.querySelectorAll('.doctor-card');
            cards.forEach(card => {
                const name = card.querySelector('h3')?.textContent.toLowerCase() || '';
                const specialty = card.querySelector('.specialty')?.textContent.toLowerCase() || '';
                card.style.display = (name.includes(query) || specialty.includes(query)) ? '' : 'none';
            });
        });
    }
}

// ---- Form Validation ----
function validateBookingForm() {
    const dateInput = document.getElementById('selected-date');
    const timeInput = document.getElementById('selected-time');
    
    if (!dateInput?.value) {
        showToast('Please select a date.', 'warning');
        return false;
    }
    if (!timeInput?.value) {
        showToast('Please select a time slot.', 'warning');
        return false;
    }
    return true;
}

function showToast(message, type = 'info') {
    const container = document.querySelector('.flash-messages') || createFlashContainer();
    const flash = document.createElement('div');
    flash.className = `flash flash-${type}`;
    flash.innerHTML = `${message}<button class="flash-close" onclick="this.parentElement.remove()">×</button>`;
    container.appendChild(flash);
    setTimeout(() => flash.remove(), 5000);
}

function createFlashContainer() {
    const container = document.createElement('div');
    container.className = 'flash-messages';
    document.body.appendChild(container);
    return container;
}

// Slide out animation
const style = document.createElement('style');
style.textContent = `
    @keyframes slideOut {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
    }
`;
document.head.appendChild(style);
