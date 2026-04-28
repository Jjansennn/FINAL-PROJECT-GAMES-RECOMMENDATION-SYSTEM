import './bootstrap';

import Alpine from 'alpinejs';

window.Alpine = Alpine;

// ============================================================
// ThemeManager — Dark/Light mode management
// ============================================================
const ThemeManager = {
    STORAGE_KEY: 'gamehub-theme',
    DEFAULT_THEME: 'dark',

    /**
     * Read the current theme from localStorage.
     * Falls back to DEFAULT_THEME if not set or storage is unavailable.
     * @returns {'dark'|'light'}
     */
    getTheme() {
        try {
            return localStorage.getItem(this.STORAGE_KEY) || this.DEFAULT_THEME;
        } catch (e) {
            return this.DEFAULT_THEME;
        }
    },

    /**
     * Apply a theme by adding its class to <html> and removing the other.
     * Also persists the choice to localStorage and updates toggle icons.
     * @param {'dark'|'light'} theme
     */
    applyTheme(theme) {
        const html = document.documentElement;
        html.classList.remove('dark', 'light');
        html.classList.add(theme);

        try {
            localStorage.setItem(this.STORAGE_KEY, theme);
        } catch (e) {
            // Storage unavailable (private browsing, etc.) — continue without persistence
        }

        // Update toggle icon visibility
        const sunIcon  = document.getElementById('theme-icon-sun');
        const moonIcon = document.getElementById('theme-icon-moon');
        if (sunIcon && moonIcon) {
            if (theme === 'dark') {
                sunIcon.classList.remove('hidden');
                moonIcon.classList.add('hidden');
            } else {
                sunIcon.classList.add('hidden');
                moonIcon.classList.remove('hidden');
            }
        }

        // Update mobile toggle icon visibility
        const sunIconMobile  = document.getElementById('theme-icon-sun-mobile');
        const moonIconMobile = document.getElementById('theme-icon-moon-mobile');
        if (sunIconMobile && moonIconMobile) {
            if (theme === 'dark') {
                sunIconMobile.classList.remove('hidden');
                moonIconMobile.classList.add('hidden');
            } else {
                sunIconMobile.classList.add('hidden');
                moonIconMobile.classList.remove('hidden');
            }
        }
    },

    /**
     * Toggle between dark and light mode.
     */
    toggle() {
        const current = this.getTheme();
        this.applyTheme(current === 'dark' ? 'light' : 'dark');
    },

    /**
     * Initialise the theme from localStorage (or default).
     * Should be called once when the page is ready.
     */
    init() {
        this.applyTheme(this.getTheme());
    },
};

// Expose to window so it can be called from inline HTML onclick attributes
window.ThemeManager = ThemeManager;

Alpine.start();

// Initialise theme after Alpine has started
document.addEventListener('alpine:init', () => {
    ThemeManager.init();
});
