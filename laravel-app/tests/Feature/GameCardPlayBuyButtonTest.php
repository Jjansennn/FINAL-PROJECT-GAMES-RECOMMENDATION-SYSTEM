<?php

namespace Tests\Feature;

use App\Models\User;
use App\Services\FlaskApiService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Route;
use Tests\TestCase;

/**
 * Property 15: Play/Buy Button Label Consistent with Price
 * =========================================================
 * Validates Requirement 26.1:
 *
 *   For a game with price_final == 0, the rendered game card must contain
 *   a "Play" button. For a game with price_final > 0, the rendered game
 *   card must contain a "Buy" button.
 *
 * Strategy
 * ---------
 * We render the game detail page (games/show.blade.php) and the homepage
 * (which uses the game-card component) via Laravel's HTTP test client,
 * injecting a mock FlaskApiService so no running Flask server is needed.
 *
 * The core property is:
 *
 *   price_final == 0  →  rendered HTML contains "Play"  (and not "Buy")
 *   price_final >  0  →  rendered HTML contains "Buy"   (and not "Play")
 *
 * This is verified across:
 *   1. The game-card component (rendered via the homepage game grid).
 *   2. The game detail page (games/show.blade.php).
 *   3. Both authenticated and guest user contexts.
 *   4. A parametrised sweep over varied price values.
 */
class GameCardPlayBuyButtonTest extends TestCase
{
    use RefreshDatabase;

    // -----------------------------------------------------------------------
    // Helpers
    // -----------------------------------------------------------------------

    /**
     * Build a minimal game array for a free game (price_final == 0).
     */
    private function freeGame(int $appId = 10): array
    {
        return [
            'app_id'         => $appId,
            'title'          => 'Free Test Game',
            'positive_ratio' => 85.0,
            'price_final'    => 0.0,
            'date_release'   => '2022-01-01',
            'tags'           => ['Action', 'Adventure'],
            'description'    => 'A free game for testing.',
        ];
    }

    /**
     * Build a minimal game array for a paid game (price_final > 0).
     */
    private function paidGame(int $appId = 20, float $price = 9.99): array
    {
        return [
            'app_id'         => $appId,
            'title'          => 'Paid Test Game',
            'positive_ratio' => 72.0,
            'price_final'    => $price,
            'date_release'   => '2021-06-15',
            'tags'           => ['RPG', 'Strategy'],
            'description'    => 'A paid game for testing.',
        ];
    }

    /**
     * Bind a mock FlaskApiService that returns the given game for detail/similar calls.
     */
    private function mockApiWithGame(array $game, array $similarGames = []): void
    {
        $mock = $this->createMock(FlaskApiService::class);

        $mock->method('getGameDetails')->willReturn($game);
        $mock->method('getSimilarGames')->willReturn($similarGames);
        $mock->method('getPopularGames')->willReturn([$game]);
        $mock->method('getUserRecommendations')->willReturn([$game]);
        $mock->method('getUserInteractions')->willReturn([]);

        $this->app->instance(FlaskApiService::class, $mock);
    }

    // -----------------------------------------------------------------------
    // Property 15 — game-card component (via homepage)
    // -----------------------------------------------------------------------

    /**
     * A free game card (price_final == 0) must contain "Play" and not "Buy".
     *
     * Validates: Requirement 26.1
     */
    public function test_free_game_card_shows_play_button_for_guest(): void
    {
        $this->mockApiWithGame($this->freeGame());

        $response = $this->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Core property: "Play" must appear in the rendered card
        $this->assertStringContainsString(
            'Play',
            $html,
            'Expected "Play" button text in game card for a free game (price_final == 0).'
        );

        // "Buy" must NOT appear as a button label for a free game
        $this->assertStringNotContainsString(
            '🛒 Buy',
            $html,
            'Unexpected "Buy" button text in game card for a free game (price_final == 0).'
        );
    }

    /**
     * A paid game card (price_final > 0) must contain "Buy" and not "Play".
     *
     * Validates: Requirement 26.1
     */
    public function test_paid_game_card_shows_buy_button_for_guest(): void
    {
        $this->mockApiWithGame($this->paidGame());

        $response = $this->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Core property: "Buy" must appear in the rendered card
        $this->assertStringContainsString(
            'Buy',
            $html,
            'Expected "Buy" button text in game card for a paid game (price_final > 0).'
        );

        // "▶ Play" must NOT appear as a button label for a paid game
        $this->assertStringNotContainsString(
            '▶ Play',
            $html,
            'Unexpected "Play" button text in game card for a paid game (price_final > 0).'
        );
    }

    /**
     * An authenticated user sees "Play" for a free game card.
     *
     * Validates: Requirement 26.1
     */
    public function test_free_game_card_shows_play_button_for_authenticated_user(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithGame($this->freeGame());

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            '▶ Play',
            $html,
            'Expected "▶ Play" button text in game card for a free game when authenticated.'
        );
        $this->assertStringNotContainsString(
            '🛒 Buy',
            $html,
            'Unexpected "🛒 Buy" button text in game card for a free game when authenticated.'
        );
    }

    /**
     * An authenticated user sees "Buy" for a paid game card.
     *
     * Validates: Requirement 26.1
     */
    public function test_paid_game_card_shows_buy_button_for_authenticated_user(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithGame($this->paidGame());

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            '🛒 Buy',
            $html,
            'Expected "🛒 Buy" button text in game card for a paid game when authenticated.'
        );
        $this->assertStringNotContainsString(
            '▶ Play',
            $html,
            'Unexpected "▶ Play" button text in game card for a paid game when authenticated.'
        );
    }

    // -----------------------------------------------------------------------
    // Property 15 — game detail page (games/show.blade.php)
    // -----------------------------------------------------------------------

    /**
     * The game detail page for a free game must show "Play Now".
     *
     * Validates: Requirement 26.1 (detail page Play/Buy button)
     */
    public function test_free_game_detail_page_shows_play_now_button(): void
    {
        $game = $this->freeGame(appId: 10);
        $this->mockApiWithGame($game);

        $response = $this->get('/games/10');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            'Play Now',
            $html,
            'Expected "Play Now" on the detail page for a free game (price_final == 0).'
        );
        $this->assertStringNotContainsString(
            'Buy Now',
            $html,
            'Unexpected "Buy Now" on the detail page for a free game (price_final == 0).'
        );
    }

    /**
     * The game detail page for a paid game must show "Buy Now".
     *
     * Validates: Requirement 26.1 (detail page Play/Buy button)
     */
    public function test_paid_game_detail_page_shows_buy_now_button(): void
    {
        $game = $this->paidGame(appId: 20, price: 14.99);
        $this->mockApiWithGame($game);

        $response = $this->get('/games/20');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            'Buy Now',
            $html,
            'Expected "Buy Now" on the detail page for a paid game (price_final > 0).'
        );
        $this->assertStringNotContainsString(
            'Play Now',
            $html,
            'Unexpected "Play Now" on the detail page for a paid game (price_final > 0).'
        );
    }

    // -----------------------------------------------------------------------
    // Property 15 — data-action attribute consistency
    // -----------------------------------------------------------------------

    /**
     * The game card button for a free game must have data-action="play".
     *
     * Validates: Requirement 26.1
     */
    public function test_free_game_card_button_has_data_action_play(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithGame($this->freeGame());

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $response->assertSee('data-action="play"', escape: false);
    }

    /**
     * The game card button for a paid game must have data-action="buy".
     *
     * Validates: Requirement 26.1
     */
    public function test_paid_game_card_button_has_data_action_buy(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithGame($this->paidGame());

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $response->assertSee('data-action="buy"', escape: false);
    }

    // -----------------------------------------------------------------------
    // Property 15 — parametrised sweep over varied price values
    // -----------------------------------------------------------------------

    /**
     * For each price value, assert the correct button label is rendered.
     *
     * Validates: Requirement 26.1
     */
    #[\PHPUnit\Framework\Attributes\DataProvider('priceProvider')]
    public function test_button_label_consistent_with_price(
        float $price,
        string $expectedLabel,
        string $unexpectedLabel
    ): void {
        $game = [
            'app_id'         => 99,
            'title'          => "Test Game (price={$price})",
            'positive_ratio' => 80.0,
            'price_final'    => $price,
            'date_release'   => '2023-01-01',
            'tags'           => [],
            'description'    => 'Test description.',
        ];

        $this->mockApiWithGame($game);

        $response = $this->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            $expectedLabel,
            $html,
            "Expected \"{$expectedLabel}\" for price_final={$price}."
        );
        $this->assertStringNotContainsString(
            $unexpectedLabel,
            $html,
            "Unexpected \"{$unexpectedLabel}\" for price_final={$price}."
        );
    }

    /**
     * Data provider: (price, expected_label, unexpected_label)
     *
     * Covers:
     *   - Exactly zero (free)
     *   - Very small positive price (paid)
     *   - Typical prices (paid)
     *   - High price (paid)
     */
    public static function priceProvider(): array
    {
        return [
            'free_exact_zero'       => [0.0,    '▶ Play', '🛒 Buy'],
            'paid_one_cent'         => [0.01,   '🛒 Buy', '▶ Play'],
            'paid_typical_low'      => [4.99,   '🛒 Buy', '▶ Play'],
            'paid_typical_mid'      => [9.99,   '🛒 Buy', '▶ Play'],
            'paid_typical_high'     => [29.99,  '🛒 Buy', '▶ Play'],
            'paid_premium'          => [59.99,  '🛒 Buy', '▶ Play'],
            'paid_very_high'        => [199.99, '🛒 Buy', '▶ Play'],
        ];
    }
}
