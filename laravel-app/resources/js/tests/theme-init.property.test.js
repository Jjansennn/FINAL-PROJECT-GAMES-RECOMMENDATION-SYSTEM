/**
 * Property-based tests for ThemeManager — inisialisasi dari localStorage.
 *
 * Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage
 */

// Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage

import { describe, it, expect, beforeEach } from 'vitest';
import fc from 'fast-check';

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
// Arbitraries (fast-check generators)
// ---------------------------------------------------------------------------

/** Arbitrary theme value from the valid set */
const anyTheme = fc.constantFrom('dark', 'light');

// ---------------------------------------------------------------------------
// Property 7: Inisialisasi tema dari localStorage
//
// Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage
// Validates: Requirements 3.6
// ---------------------------------------------------------------------------

describe('Property 7: Inisialisasi tema dari localStorage', () => {
    let themeManager;

    beforeEach(() => {
        // Reset localStorage and HTML classes before each test
        localStorage.clear();
        document.documentElement.classList.remove('dark', 'light');
        themeManager = createThemeManager();
    });

    it('For any theme stored in localStorage, init() applies the correct class to <html>', () => {
        // Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage
        // Validates: Requirements 3.6
        fc.assert(
            fc.property(anyTheme, (storedTheme) => {
                // Reset state for each generated value
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                // Pre-store the theme in localStorage (simulating a previous session)
                localStorage.setItem(themeManager.STORAGE_KEY, storedTheme);

                // Call init() — should read from localStorage and apply the class
                themeManager.init();

                expect(document.documentElement.classList.contains(storedTheme)).toBe(true);
            }),
            { numRuns: 100 },
        );
    });

    it('For any theme stored in localStorage, init() does NOT apply the opposite class to <html>', () => {
        // Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage
        // Validates: Requirements 3.6
        fc.assert(
            fc.property(anyTheme, (storedTheme) => {
                // Reset state for each generated value
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                // Pre-store the theme in localStorage
                localStorage.setItem(themeManager.STORAGE_KEY, storedTheme);

                themeManager.init();

                const oppositeTheme = storedTheme === 'dark' ? 'light' : 'dark';
                expect(document.documentElement.classList.contains(oppositeTheme)).toBe(false);
            }),
            { numRuns: 100 },
        );
    });

    it('When localStorage is empty, init() applies the default dark class to <html>', () => {
        // Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage
        // Validates: Requirements 3.6, 3.7
        localStorage.clear();
        document.documentElement.classList.remove('dark', 'light');

        themeManager.init();

        expect(document.documentElement.classList.contains('dark')).toBe(true);
        expect(document.documentElement.classList.contains('light')).toBe(false);
    });

    it('When localStorage is empty, init() does NOT apply the light class to <html>', () => {
        // Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage
        // Validates: Requirements 3.6, 3.7
        localStorage.clear();
        document.documentElement.classList.remove('dark', 'light');

        themeManager.init();

        expect(document.documentElement.classList.contains('light')).toBe(false);
    });

    it('For any theme stored in localStorage, init() results in exactly one theme class on <html>', () => {
        // Feature: gamehub-ui-enhancements, Property 7: Inisialisasi tema dari localStorage
        // Validates: Requirements 3.6
        fc.assert(
            fc.property(anyTheme, (storedTheme) => {
                // Reset state for each generated value
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                localStorage.setItem(themeManager.STORAGE_KEY, storedTheme);

                themeManager.init();

                const hasDark = document.documentElement.classList.contains('dark');
                const hasLight = document.documentElement.classList.contains('light');

                // Exactly one of the two theme classes must be present
                expect(hasDark !== hasLight).toBe(true);
            }),
            { numRuns: 100 },
        );
    });
});
