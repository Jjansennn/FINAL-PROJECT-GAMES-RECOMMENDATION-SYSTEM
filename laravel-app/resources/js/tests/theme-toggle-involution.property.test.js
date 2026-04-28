/**
 * Property-based tests for ThemeManager — toggle involusi.
 *
 * Feature: gamehub-ui-enhancements, Property 6: Toggle adalah involusi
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
// Property 6: Toggle adalah involusi
//
// Feature: gamehub-ui-enhancements, Property 6: Toggle adalah involusi
// Validates: Requirements 3.2
// ---------------------------------------------------------------------------

describe('Property 6: Toggle adalah involusi', () => {
    let themeManager;

    beforeEach(() => {
        // Reset localStorage and HTML classes before each test
        localStorage.clear();
        document.documentElement.classList.remove('dark', 'light');
        themeManager = createThemeManager();
    });

    it('For any initial theme, calling toggle() twice returns to the original theme', () => {
        // Feature: gamehub-ui-enhancements, Property 6: Toggle adalah involusi
        // Validates: Requirements 3.2
        fc.assert(
            fc.property(anyTheme, (initialTheme) => {
                // Reset state for each generated value
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                // Set the initial theme
                themeManager.applyTheme(initialTheme);
                const themeBefore = themeManager.getTheme();

                // Toggle twice — should be an involution (f(f(x)) = x)
                themeManager.toggle();
                themeManager.toggle();

                const themeAfter = themeManager.getTheme();

                expect(themeAfter).toBe(themeBefore);
            }),
            { numRuns: 100 },
        );
    });

    it('For any initial theme, a single toggle() switches to the opposite theme', () => {
        // Feature: gamehub-ui-enhancements, Property 6: Toggle adalah involusi
        // Validates: Requirements 3.2
        fc.assert(
            fc.property(anyTheme, (initialTheme) => {
                // Reset state for each generated value
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                themeManager.applyTheme(initialTheme);
                themeManager.toggle();

                const expectedTheme = initialTheme === 'dark' ? 'light' : 'dark';
                expect(themeManager.getTheme()).toBe(expectedTheme);
            }),
            { numRuns: 100 },
        );
    });

    it('For any initial theme, toggle() twice also restores the HTML class on <html>', () => {
        // Feature: gamehub-ui-enhancements, Property 6: Toggle adalah involusi
        // Validates: Requirements 3.2
        fc.assert(
            fc.property(anyTheme, (initialTheme) => {
                // Reset state for each generated value
                localStorage.clear();
                document.documentElement.classList.remove('dark', 'light');

                themeManager.applyTheme(initialTheme);

                themeManager.toggle();
                themeManager.toggle();

                expect(document.documentElement.classList.contains(initialTheme)).toBe(true);
                const oppositeTheme = initialTheme === 'dark' ? 'light' : 'dark';
                expect(document.documentElement.classList.contains(oppositeTheme)).toBe(false);
            }),
            { numRuns: 100 },
        );
    });
});
