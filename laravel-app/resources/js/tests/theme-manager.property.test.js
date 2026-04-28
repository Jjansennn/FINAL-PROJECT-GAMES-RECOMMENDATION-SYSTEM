/**
 * Property-based tests for ThemeManager — round-trip.
 *
 * Feature: gamehub-ui-enhancements
 */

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
// Property 5: Theme preference round-trip
//
// Feature: gamehub-ui-enhancements, Property 5: Theme preference round-trip
// Validates: Requirements 3.5
// ---------------------------------------------------------------------------

describe('Property 5: Theme preference round-trip', () => {
    let themeManager;

    beforeEach(() => {
        // Reset localStorage and HTML classes before each test
        localStorage.clear();
        document.documentElement.classList.remove('dark', 'light');
        themeManager = createThemeManager();
    });

    it('For any theme from [dark, light], applyTheme(theme) then getTheme() returns the same value', () => {
        // Feature: gamehub-ui-enhancements, Property 5: Theme preference round-trip
        // Validates: Requirements 3.5
        fc.assert(
            fc.property(anyTheme, (theme) => {
                // Reset state for each generated value
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                themeManager.applyTheme(theme);
                const retrieved = themeManager.getTheme();

                expect(retrieved).toBe(theme);
            }),
            { numRuns: 100 },
        );
    });

    it('For any theme, applyTheme persists the value to localStorage under the correct key', () => {
        // Feature: gamehub-ui-enhancements, Property 5: Theme preference round-trip
        // Validates: Requirements 3.5
        fc.assert(
            fc.property(anyTheme, (theme) => {
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                themeManager.applyTheme(theme);

                expect(localStorage.getItem(themeManager.STORAGE_KEY)).toBe(theme);
            }),
            { numRuns: 100 },
        );
    });

    it('For any sequence of theme applications, getTheme() always reflects the last applied theme', () => {
        // Feature: gamehub-ui-enhancements, Property 5: Theme preference round-trip
        // Validates: Requirements 3.5
        fc.assert(
            fc.property(fc.array(anyTheme, { minLength: 1, maxLength: 10 }), (themes) => {
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                for (const theme of themes) {
                    themeManager.applyTheme(theme);
                }

                const lastTheme = themes[themes.length - 1];
                expect(themeManager.getTheme()).toBe(lastTheme);
            }),
            { numRuns: 100 },
        );
    });
});
