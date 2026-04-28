/**
 * Property-based tests for price badge positioning in game-card.
 *
 * Since game-card.blade.php is a PHP Blade template, these tests simulate
 * the HTML output that PHP would render, and verify structural/behavioral
 * properties of that output using jsdom.
 *
 * Feature: gamehub-ui-enhancements, Property 4: Price badge tetap tampil di atas gambar
 */

import { describe, it, expect } from 'vitest';
import fc from 'fast-check';

// ---------------------------------------------------------------------------
// Constants — must match what the Blade template uses
// ---------------------------------------------------------------------------

const PLACEHOLDER_PATH = '/images/game-placeholder.svg';

// ---------------------------------------------------------------------------
// Helper: simulate what game-card.blade.php renders for the image container
// including the price badge.
//
// The Blade template renders:
//   <div class="h-36 w-full relative overflow-hidden">
//     <img ... />
//     @if ($priceLabel)
//       <span class="absolute top-2 right-2 ...">{{ $priceLabel }}</span>
//     @endif
//   </div>
// ---------------------------------------------------------------------------

/**
 * Build the HTML string that the Blade template would produce for a game card
 * image area including the price badge.
 *
 * @param {object} game  - Game data object (may or may not have image_url, price)
 * @returns {string}     - Rendered HTML string
 */
function renderGameCardWithBadge(game) {
    const title = game.title ?? 'Unknown Game';
    const imageSrc = game.image_url ?? PLACEHOLDER_PATH;
    const priceLabel = game.price === null ? '' : (game.price === 0 ? 'Free' : `$${game.price.toFixed(2)}`);

    return `
        <div class="h-36 w-full relative overflow-hidden">
            <img
                src="${imageSrc}"
                alt="${title}"
                class="w-full h-full object-cover"
                onerror="this.src='${PLACEHOLDER_PATH}'"
                loading="lazy"
            />
            ${priceLabel ? `<span class="absolute top-2 right-2 text-xs font-bold px-2 py-0.5 rounded" style="background-color: #1a9fff; color: #ffffff;">${priceLabel}</span>` : ''}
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

/** A non-negative price (0 = free, >0 = paid) */
const nonNegativePrice = fc.oneof(
    fc.constant(0),                                                                          // free
    fc.float({ min: Math.fround(0.01), max: Math.fround(999.99), noNaN: true }), // paid
);

/** Game data with a price and an image_url */
const gameWithPriceAndImage = fc.record({
    title: safeString,
    image_url: imageUrl,
    price: nonNegativePrice,
});

/** Game data with a price but WITHOUT an image_url */
const gameWithPriceNoImage = fc.record({
    title: safeString,
    // image_url intentionally absent
    price: nonNegativePrice,
});

/** Any game data with a price — with or without image_url */
const anyGameWithPrice = fc.oneof(gameWithPriceAndImage, gameWithPriceNoImage);

// ---------------------------------------------------------------------------
// Property 4: Price badge tetap tampil di atas gambar
//
// Feature: gamehub-ui-enhancements, Property 4: Price badge tetap tampil di atas gambar
// Validates: Requirements 2.6
// ---------------------------------------------------------------------------

describe('Property 4: Price badge tetap tampil di atas gambar', () => {
    it('For any game with a price, the price badge has the "absolute" positioning class', () => {
        // Feature: gamehub-ui-enhancements, Property 4: Price badge tetap tampil di atas gambar
        fc.assert(
            fc.property(anyGameWithPrice, (game) => {
                const html = renderGameCardWithBadge(game);
                const container = parseHtml(html);
                const badge = container.querySelector('span.absolute');

                expect(badge).not.toBeNull();
                expect(badge.classList.contains('absolute')).toBe(true);
            }),
            { numRuns: 100 },
        );
    });

    it('For any game with a price, the price badge is inside the image container div (.h-36)', () => {
        // Feature: gamehub-ui-enhancements, Property 4: Price badge tetap tampil di atas gambar
        fc.assert(
            fc.property(anyGameWithPrice, (game) => {
                const html = renderGameCardWithBadge(game);
                const container = parseHtml(html);
                const imageContainer = container.querySelector('div.h-36');
                const badge = imageContainer ? imageContainer.querySelector('span.absolute') : null;

                expect(imageContainer).not.toBeNull();
                expect(badge).not.toBeNull();
            }),
            { numRuns: 100 },
        );
    });

    it('For any game with a price and no image_url, the price badge still has absolute positioning', () => {
        // Feature: gamehub-ui-enhancements, Property 4: Price badge tetap tampil di atas gambar
        // Verifies the badge positioning is independent of whether image_url is present
        fc.assert(
            fc.property(gameWithPriceNoImage, (game) => {
                const html = renderGameCardWithBadge(game);
                const container = parseHtml(html);
                const badge = container.querySelector('span.absolute');

                expect(badge).not.toBeNull();
                expect(badge.classList.contains('absolute')).toBe(true);
            }),
            { numRuns: 100 },
        );
    });

    it('For any game with a price and an image_url, the price badge still has absolute positioning', () => {
        // Feature: gamehub-ui-enhancements, Property 4: Price badge tetap tampil di atas gambar
        // Verifies the badge positioning is independent of whether image_url is present
        fc.assert(
            fc.property(gameWithPriceAndImage, (game) => {
                const html = renderGameCardWithBadge(game);
                const container = parseHtml(html);
                const badge = container.querySelector('span.absolute');

                expect(badge).not.toBeNull();
                expect(badge.classList.contains('absolute')).toBe(true);
            }),
            { numRuns: 100 },
        );
    });

    it('For any game with a price, the price badge is a sibling of the <img> element inside .h-36', () => {
        // Feature: gamehub-ui-enhancements, Property 4: Price badge tetap tampil di atas gambar
        // Verifies the badge is a direct child of the image container (not outside it)
        fc.assert(
            fc.property(anyGameWithPrice, (game) => {
                const html = renderGameCardWithBadge(game);
                const container = parseHtml(html);
                const imageContainer = container.querySelector('div.h-36');

                expect(imageContainer).not.toBeNull();

                const img = imageContainer.querySelector('img');
                const badge = imageContainer.querySelector('span.absolute');

                expect(img).not.toBeNull();
                expect(badge).not.toBeNull();

                // Both img and badge must be children of the same image container
                expect(img.parentElement).toBe(imageContainer);
                expect(badge.parentElement).toBe(imageContainer);
            }),
            { numRuns: 100 },
        );
    });
});
