/**
 * Unit tests for ThemeManager — example-based tests.
 *
 * Feature: gamehub-ui-enhancements
 * Requirements: 3.2, 3.5, 3.6, 3.7
 */

import { describe, it, expect, beforeEach } from 'vitest';

// ---------------------------------------------------------------------------
// Standalone ThemeManager for testing (mirrors app.js implementation)
// Defined here to avoid Alpine.js dependency from app.js
// ---------------------------------------------------------------------------

function createThemeManager() {
    const STORAGE_KEY = 'gamehub-theme';
    const DEFAULT_THEME = 'dark';

    return {
        STORAGE_KEY,
        DEFAULT_THEME,
        getTheme() {
            try {
                return localStorage.getItem(STORAGE_KEY) || DEFAULT_THEME;
            } catch (e) {
                return DEFAULT_THEME;
            }
        },
        applyTheme(theme) {
            const html = document.documentElement;
            html.classList.remove('dark', 'light');
            html.classList.add(theme);
            try {
                localStorage.setItem(STORAGE_KEY, theme);
            } catch (e) {}
            // Update toggle icons if present
            const sunIcon = document.getElementById('theme-icon-sun');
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
        },
        toggle() {
            const current = this.getTheme();
            this.applyTheme(current === 'dark' ? 'light' : 'dark');
        },
        init() {
            this.applyTheme(this.getTheme());
        },
    };
}

// ---------------------------------------------------------------------------
// Unit Tests
// ---------------------------------------------------------------------------

describe('ThemeManager unit tests', () => {
    let themeManager;

    beforeEach(() => {
        localStorage.clear();
        document.documentElement.classList.remove('dark', 'light');
        themeManager = createThemeManager();
    });

    // Requirements: 3.7
    it('getTheme() returns "dark" when localStorage is empty', () => {
        const theme = themeManager.getTheme();
        expect(theme).toBe('dark');
    });

    // Requirements: 3.5
    it('getTheme() returns the stored value from localStorage', () => {
        localStorage.setItem('gamehub-theme', 'light');
        const theme = themeManager.getTheme();
        expect(theme).toBe('light');
    });

    // Requirements: 3.2, 3.5
    it('applyTheme("light") adds class "light" and removes class "dark" from <html>', () => {
        // Start with dark applied
        document.documentElement.classList.add('dark');

        themeManager.applyTheme('light');

        expect(document.documentElement.classList.contains('light')).toBe(true);
        expect(document.documentElement.classList.contains('dark')).toBe(false);
    });

    // Requirements: 3.2, 3.5
    it('applyTheme("dark") adds class "dark" and removes class "light" from <html>', () => {
        // Start with light applied
        document.documentElement.classList.add('light');

        themeManager.applyTheme('dark');

        expect(document.documentElement.classList.contains('dark')).toBe(true);
        expect(document.documentElement.classList.contains('light')).toBe(false);
    });

    // Requirements: 3.2
    it('toggle() switches from "dark" to "light"', () => {
        // Set initial state to dark
        themeManager.applyTheme('dark');

        themeManager.toggle();

        expect(themeManager.getTheme()).toBe('light');
        expect(document.documentElement.classList.contains('light')).toBe(true);
        expect(document.documentElement.classList.contains('dark')).toBe(false);
    });

    // Requirements: 3.2
    it('toggle() switches from "light" to "dark"', () => {
        // Set initial state to light
        themeManager.applyTheme('light');

        themeManager.toggle();

        expect(themeManager.getTheme()).toBe('dark');
        expect(document.documentElement.classList.contains('dark')).toBe(true);
        expect(document.documentElement.classList.contains('light')).toBe(false);
    });
});
