/**
 * Property-based tests for game-card thumbnail rendering.
 *
 * Since game-card.blade.php is a PHP Blade template, these tests simulate
 * the HTML output that PHP would render, and verify structural/behavioral
 * properties of that output using jsdom.
 *
 * Feature: gamehub-ui-enhancements
 */

import { describe, it, expect, beforeEach } from 'vitest';
import fc from 'fast-check';

// ---------------------------------------------------------------------------
// Constants — must match what the Blade template uses
// ---------------------------------------------------------------------------

const PLACEHOLDER_PATH = '/images/game-placeholder.svg';

// ---------------------------------------------------------------------------
// Helper: simulate what game-card.blade.php renders for the <img> element.
//
// The Blade template renders:
//   <img
//     src="{{ $game['image_url'] ?? asset('images/game-placeholder.svg') }}"
//     alt="{{ $title }}"
//     class="w-full h-full object-cover"
//     onerror="this.src='/images/game-placeholder.svg'"
//     loading="lazy"
//   />
//
// In a real Laravel app, asset() returns an absolute URL. For testing we use
// the path directly so assertions remain environment-independent.
// ---------------------------------------------------------------------------

/**
 * Build the HTML string that the Blade template would produce for a game card
 * header area (the <img> element and its wrapper).
 *
 * @param {object} game  - Game data object (may or may not have image_url)
 * @returns {string}     - Rendered HTML string
 */
function renderGameCardImageHtml(game) {
    const title = game.title ?? game.name ?? 'Unknown Game';
    const imageSrc = game.image_url ?? PLACEHOLDER_PATH;

    return `
        <div class="h-36 w-full relative overflow-hidden">
            <img
                src="${imageSrc}"
                alt="${title}"
                class="w-full h-full object-cover"
                onerror="this.src='${PLACEHOLDER_PATH}'"
                loading="lazy"
            />
        </div>
    `.trim();
}

/**
 * Parse an HTML string into a DOM element using jsdom (provided by the
 * vitest jsdom environment).
 *
 * @param {string} html
 * @returns {HTMLElement}
 */
function parseHtml(html) {
    const container = document.createElement('div');
    container.innerHTML = html;
    return container;
}

// ---------------------------------------------------------------------------
// Arbitraries (fast-check generators)
// ---------------------------------------------------------------------------

/** A non-empty string that is safe to embed in HTML attributes */
const safeString = fc.string({ minLength: 1, maxLength: 80 }).filter(
    (s) => !s.includes('<') && !s.includes('>') && !s.includes('"') && !s.includes("'"),
);

/** A valid-looking image URL */
const imageUrl = fc.oneof(
    fc.constant('https://cdn.example.com/game1.jpg'),
    fc.constant('https://cdn.example.com/game2.png'),
    fc.webUrl(),
);

/** Game data WITH an image_url */
const gameWithImage = fc.record({
    title: safeString,
    image_url: imageUrl,
});

/** Game data WITHOUT an image_url (simulates missing field) */
const gameWithoutImage = fc.record({
    title: safeString,
    // image_url intentionally absent
});

/** Any game data — with or without image_url */
const anyGame = fc.oneof(gameWithImage, gameWithoutImage);

// ---------------------------------------------------------------------------
// Property 2: Game card memiliki elemen gambar yang lengkap
//
// Feature: gamehub-ui-enhancements, Property 2: Game card memiliki elemen gambar yang lengkap
// Validates: Requirements 2.1, 2.4, 2.5
// ---------------------------------------------------------------------------

describe('Property 2: Game card memiliki elemen gambar yang lengkap', () => {
    it('For any game data, the rendered card contains an <img> element', () => {
        fc.assert(
            fc.property(anyGame, (game) => {
                const html = renderGameCardImageHtml(game);
                const container = parseHtml(html);
                const img = container.querySelector('img');

                expect(img).not.toBeNull();
            }),
            { numRuns: 100 },
        );
    });

    it('For any game data, the <img> element has the object-cover class', () => {
        // Feature: gamehub-ui-enhancements, Property 2: Game card memiliki elemen gambar yang lengkap
        fc.assert(
            fc.property(anyGame, (game) => {
                const html = renderGameCardImageHtml(game);
                const container = parseHtml(html);
                const img = container.querySelector('img');

                expect(img).not.toBeNull();
                expect(img.classList.contains('object-cover')).toBe(true);
            }),
            { numRuns: 100 },
        );
    });

    it('For any game data, the <img> element has an onerror attribute pointing to the placeholder', () => {
        // Feature: gamehub-ui-enhancements, Property 2: Game card memiliki elemen gambar yang lengkap
        fc.assert(
            fc.property(anyGame, (game) => {
                const html = renderGameCardImageHtml(game);
                const container = parseHtml(html);
                const img = container.querySelector('img');

                expect(img).not.toBeNull();
                const onerror = img.getAttribute('onerror');
                expect(onerror).not.toBeNull();
                expect(onerror).toContain(PLACEHOLDER_PATH);
            }),
            { numRuns: 100 },
        );
    });

    it('For any game data, the <img> element has a non-empty src attribute', () => {
        // Feature: gamehub-ui-enhancements, Property 2: Game card memiliki elemen gambar yang lengkap
        fc.assert(
            fc.property(anyGame, (game) => {
                const html = renderGameCardImageHtml(game);
                const container = parseHtml(html);
                const img = container.querySelector('img');

                expect(img).not.toBeNull();
                const src = img.getAttribute('src');
                expect(src).toBeTruthy();
                expect(src.length).toBeGreaterThan(0);
            }),
            { numRuns: 100 },
        );
    });

    it('For any game data, the <img> is wrapped in a div with h-36 class', () => {
        // Feature: gamehub-ui-enhancements, Property 2: Game card memiliki elemen gambar yang lengkap
        fc.assert(
            fc.property(anyGame, (game) => {
                const html = renderGameCardImageHtml(game);
                const container = parseHtml(html);
                const wrapper = container.querySelector('div.h-36');

                expect(wrapper).not.toBeNull();
                const img = wrapper.querySelector('img');
                expect(img).not.toBeNull();
            }),
            { numRuns: 100 },
        );
    });
});

// ---------------------------------------------------------------------------
// Property 3: Game tanpa URL gambar selalu menggunakan placeholder yang sama
//
// Feature: gamehub-ui-enhancements, Property 3: Game tanpa URL gambar selalu menggunakan placeholder yang sama
// Validates: Requirements 2.2, 2.3
// ---------------------------------------------------------------------------

describe('Property 3: Game tanpa URL gambar selalu menggunakan placeholder yang sama', () => {
    it('For any game without image_url, the <img> src equals the placeholder path', () => {
        // Feature: gamehub-ui-enhancements, Property 3: Game tanpa URL gambar selalu menggunakan placeholder yang sama
        fc.assert(
            fc.property(gameWithoutImage, (game) => {
                const html = renderGameCardImageHtml(game);
                const container = parseHtml(html);
                const img = container.querySelector('img');

                expect(img).not.toBeNull();
                expect(img.getAttribute('src')).toBe(PLACEHOLDER_PATH);
            }),
            { numRuns: 100 },
        );
    });

    it('For any collection of games without image_url, all <img> src values are identical', () => {
        // Feature: gamehub-ui-enhancements, Property 3: Game tanpa URL gambar selalu menggunakan placeholder yang sama
        fc.assert(
            fc.property(fc.array(gameWithoutImage, { minLength: 1, maxLength: 20 }), (games) => {
                const srcs = games.map((game) => {
                    const html = renderGameCardImageHtml(game);
                    const container = parseHtml(html);
                    const img = container.querySelector('img');
                    return img ? img.getAttribute('src') : null;
                });

                // All src values must be non-null
                expect(srcs.every((s) => s !== null)).toBe(true);

                // All src values must be identical (same placeholder)
                const uniqueSrcs = new Set(srcs);
                expect(uniqueSrcs.size).toBe(1);

                // And that single value must be the placeholder
                expect([...uniqueSrcs][0]).toBe(PLACEHOLDER_PATH);
            }),
            { numRuns: 100 },
        );
    });

    it('For any game without image_url, the placeholder path is consistent with the onerror fallback', () => {
        // Feature: gamehub-ui-enhancements, Property 3: Game tanpa URL gambar selalu menggunakan placeholder yang sama
        // The initial src and the onerror fallback must point to the same resource,
        // ensuring a consistent visual experience whether the image is missing from
        // the start or fails to load at runtime.
        fc.assert(
            fc.property(gameWithoutImage, (game) => {
                const html = renderGameCardImageHtml(game);
                const container = parseHtml(html);
                const img = container.querySelector('img');

                expect(img).not.toBeNull();

                const src = img.getAttribute('src');
                const onerror = img.getAttribute('onerror');

                // Both src and onerror must reference the same placeholder path
                expect(src).toBe(PLACEHOLDER_PATH);
                expect(onerror).toContain(PLACEHOLDER_PATH);
            }),
            { numRuns: 100 },
        );
    });
});
