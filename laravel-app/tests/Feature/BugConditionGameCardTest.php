<?php

namespace Tests\Feature;

use App\Models\User;
use App\Services\FlaskApiService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

/**
 * Property 1: Bug Condition — Interacted Game Still Shows Buy Button
 * ==================================================================
 * Validates Requirements 1.4, 1.5, 2.5, 2.6 (bugfix spec: gamehub-recommendation-bugs)
 *
 * This test encodes the EXPECTED (correct) behavior of the game-card component.
 * On UNFIXED code it is expected to FAIL — the failure is the counterexample
 * that proves Bug 3 exists.
 *
 * Bug Summary (Bug 3)
 * -------------------
 * The game-card component does not accept an `$interactedIds` prop.
 * When a user has already bought or played a game, the card still renders
 * the "🛒 Buy" or "▶ Play" button instead of showing an "In Library" badge.
 * This is because the component has no mechanism to receive or check whether
 * the current game's app_id is in the user's interacted set.
 *
 * Expected Behavior (after fix)
 * ------------------------------
 * When a game card is rendered with `$interactedIds` containing the game's
 * app_id, the card SHALL:
 *   - NOT render a button with data-action="buy" or data-action="play"
 *   - Render an "In Library" badge instead
 *
 * Counterexample documented
 * --------------------------
 * game-card rendered with $game = ['app_id' => 123, 'price_final' => 29.99]
 * and $interactedIds = [123] still shows data-action="buy" and does NOT
 * show "In Library". This confirms Bug 3 exists.
 */
class BugConditionGameCardTest extends TestCase
{
    use RefreshDatabase;

    // -----------------------------------------------------------------------
    // Helpers
    // -----------------------------------------------------------------------

    /**
     * Build a minimal paid game array for the bug condition test.
     */
    private function paidGame(int $appId = 123, float $price = 29.99): array
    {
        return [
            'app_id'         => $appId,
            'title'          => 'Bug Condition Test Game',
            'positive_ratio' => 80.0,
            'price_final'    => $price,
            'date_release'   => '2022-06-01',
            'tags'           => ['Action'],
            'description'    => 'A paid game for bug condition testing.',
        ];
    }

    /**
     * Bind a mock FlaskApiService that returns the given game and simulates
     * the user having interacted with it (so the controller passes interactedIds).
     *
     * @param array $game           The game to return from API calls.
     * @param array $interactions   Interaction records to return for the user.
     */
    private function mockApiWithInteractedGame(array $game, array $interactions = []): void
    {
        $mock = $this->createMock(FlaskApiService::class);

        $mock->method('getGameDetails')->willReturn($game);
        $mock->method('getSimilarGames')->willReturn([]);
        $mock->method('getPopularGames')->willReturn([$game]);
        $mock->method('getUserRecommendations')->willReturn([$game]);
        $mock->method('getUserInteractions')->willReturn($interactions);

        $this->app->instance(FlaskApiService::class, $mock);
    }

    // -----------------------------------------------------------------------
    // Bug Condition Test — Bug 3
    // -----------------------------------------------------------------------

    /**
     * Bug 3: A game card rendered for a user who has interacted with that game
     * must NOT show data-action="buy" and MUST show "In Library".
     *
     * On UNFIXED code: the game-card component does not accept $interactedIds,
     * so it always renders the Buy/Play button regardless of interaction status.
     * This test FAILS on unfixed code (confirms Bug 3 exists).
     *
     * Counterexample: game card for app_id=123 with $interactedIds=[123]
     * still shows data-action="buy" and does NOT show "In Library".
     *
     * Validates: Requirements 1.4, 1.5, 2.5, 2.6
     */
    public function test_interacted_game_card_does_not_show_buy_button(): void
    {
        $user = User::factory()->create();

        $game = $this->paidGame(appId: 123, price: 29.99);

        // Simulate the user having interacted with this game (app_id=123)
        $interactions = [
            [
                'user_id'   => $user->id,
                'app_id'    => 123,
                'action'    => 'buy',
                'timestamp' => '2024-01-01T12:00:00Z',
                'title'     => 'Bug Condition Test Game',
            ],
        ];

        $this->mockApiWithInteractedGame($game, $interactions);

        // Render the homepage which uses game-card component via game-grid
        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // BUG 3 CONFIRMED if this assertion FAILS:
        // On unfixed code, data-action="buy" IS present because the component
        // does not accept $interactedIds and always renders the Buy button.
        $this->assertStringNotContainsString(
            'data-action="buy"',
            $html,
            'BUG 3 CONFIRMED: game card for interacted game (app_id=123) still '
            . 'contains data-action="buy". The game-card component does not accept '
            . '$interactedIds prop, so it cannot suppress the Buy button for '
            . 'games the user has already purchased. '
            . 'Counterexample: $game=[app_id=>123, price_final=>29.99], '
            . '$interactedIds=[123] → card still shows Buy button.'
        );

        // BUG 3 CONFIRMED if this assertion FAILS:
        // On unfixed code, "In Library" is NOT present because the component
        // has no logic to render the library badge.
        $this->assertStringContainsString(
            'In Library',
            $html,
            'BUG 3 CONFIRMED: game card for interacted game (app_id=123) does NOT '
            . 'contain "In Library" badge. The game-card component does not accept '
            . '$interactedIds prop, so it cannot render the library status badge. '
            . 'Counterexample: $game=[app_id=>123, price_final=>29.99], '
            . '$interactedIds=[123] → card does not show "In Library".'
        );
    }

    /**
     * Bug 3 (free game variant): A free game card rendered for a user who has
     * played that game must NOT show data-action="play" and MUST show "In Library".
     *
     * Validates: Requirements 1.5, 2.6
     */
    public function test_interacted_free_game_card_does_not_show_play_button(): void
    {
        $user = User::factory()->create();

        $freeGame = [
            'app_id'         => 456,
            'title'          => 'Bug Condition Free Game',
            'positive_ratio' => 75.0,
            'price_final'    => 0.0,
            'date_release'   => '2023-03-15',
            'tags'           => ['Casual'],
            'description'    => 'A free game for bug condition testing.',
        ];

        // Simulate the user having played this free game (app_id=456)
        $interactions = [
            [
                'user_id'   => $user->id,
                'app_id'    => 456,
                'action'    => 'play',
                'timestamp' => '2024-01-02T10:00:00Z',
                'title'     => 'Bug Condition Free Game',
            ],
        ];

        $mock = $this->createMock(FlaskApiService::class);
        $mock->method('getGameDetails')->willReturn($freeGame);
        $mock->method('getSimilarGames')->willReturn([]);
        $mock->method('getPopularGames')->willReturn([$freeGame]);
        $mock->method('getUserRecommendations')->willReturn([$freeGame]);
        $mock->method('getUserInteractions')->willReturn($interactions);
        $this->app->instance(FlaskApiService::class, $mock);

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // BUG 3 CONFIRMED if this assertion FAILS:
        $this->assertStringNotContainsString(
            'data-action="play"',
            $html,
            'BUG 3 CONFIRMED: game card for interacted free game (app_id=456) still '
            . 'contains data-action="play". The game-card component does not accept '
            . '$interactedIds prop, so it cannot suppress the Play button for '
            . 'games the user has already played. '
            . 'Counterexample: $game=[app_id=>456, price_final=>0.0], '
            . '$interactedIds=[456] → card still shows Play button.'
        );

        // BUG 3 CONFIRMED if this assertion FAILS:
        $this->assertStringContainsString(
            'In Library',
            $html,
            'BUG 3 CONFIRMED: game card for interacted free game (app_id=456) does NOT '
            . 'contain "In Library" badge. '
            . 'Counterexample: $game=[app_id=>456, price_final=>0.0], '
            . '$interactedIds=[456] → card does not show "In Library".'
        );
    }
}
