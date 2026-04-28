<?php

namespace Tests\Feature;

use App\Models\User;
use App\Services\FlaskApiService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

/**
 * Property 2: Preservation — Game Card Buy/Play Button for Non-Interacted Games
 * ==============================================================================
 * Validates Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8
 * (bugfix spec: gamehub-recommendation-bugs)
 *
 * Observation-First Methodology
 * ------------------------------
 * Before writing these tests, the following behaviors were observed on the
 * UNFIXED code:
 *
 * Observation 1 — game card with price_final > 0 and $interactedIds = []:
 *   Rendered HTML contains data-action="buy" and "🛒 Buy" button.
 *   → Buy button is shown for paid games when not interacted.
 *
 * Observation 2 — game card with price_final == 0 and $interactedIds = []:
 *   Rendered HTML contains data-action="play" and "▶ Play" button.
 *   → Play button is shown for free games when not interacted.
 *
 * Observation 3 — game card with empty $interactedIds (default behavior):
 *   The game-card component currently does NOT accept $interactedIds prop.
 *   Passing $interactedIds=[] is the same as not passing it (default behavior).
 *   The Buy/Play button is always rendered based on price alone.
 *
 * These tests encode the BASELINE behavior that MUST be preserved after the fix.
 * They are expected to PASS on the UNFIXED code and CONTINUE TO PASS after fix.
 *
 * Key design choice for preservation tests:
 *   - We pass $interactedIds = [] (empty — no interactions) to the game card.
 *   - This is the NON-BUGGY case: the game has not been interacted with.
 *   - The Buy/Play button MUST still be rendered for non-interacted games.
 *   - After the fix, this behavior must be preserved.
 *
 * Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8
 */
class PreservationGameCardTest extends TestCase
{
    use RefreshDatabase;

    // -----------------------------------------------------------------------
    // Helpers
    // -----------------------------------------------------------------------

    /**
     * Build a paid game array (price_final > 0).
     */
    private function paidGame(int $appId = 100, float $price = 19.99): array
    {
        return [
            'app_id'         => $appId,
            'title'          => 'Preservation Test Paid Game',
            'positive_ratio' => 85.0,
            'price_final'    => $price,
            'date_release'   => '2021-09-01',
            'tags'           => ['Action', 'RPG'],
            'description'    => 'A paid game for preservation testing.',
        ];
    }

    /**
     * Build a free game array (price_final == 0).
     */
    private function freeGame(int $appId = 200): array
    {
        return [
            'app_id'         => $appId,
            'title'          => 'Preservation Test Free Game',
            'positive_ratio' => 70.0,
            'price_final'    => 0.0,
            'date_release'   => '2022-04-15',
            'tags'           => ['Free to Play', 'Strategy'],
            'description'    => 'A free game for preservation testing.',
        ];
    }

    /**
     * Bind a mock FlaskApiService that returns the given game with NO interactions
     * for the user (empty interactedIds scenario).
     *
     * @param array $game  The game to return from API calls.
     */
    private function mockApiWithNoInteractions(array $game): void
    {
        $mock = $this->createMock(FlaskApiService::class);

        $mock->method('getGameDetails')->willReturn($game);
        $mock->method('getSimilarGames')->willReturn([]);
        $mock->method('getPopularGames')->willReturn([$game]);
        $mock->method('getUserRecommendations')->willReturn([$game]);
        // No interactions — empty array
        $mock->method('getUserInteractions')->willReturn([]);

        $this->app->instance(FlaskApiService::class, $mock);
    }

    /**
     * Bind a mock FlaskApiService that returns multiple games with NO interactions.
     *
     * @param array $games  Array of game arrays to return.
     */
    private function mockApiWithMultipleGamesNoInteractions(array $games): void
    {
        $mock = $this->createMock(FlaskApiService::class);

        $mock->method('getGameDetails')->willReturn($games[0] ?? []);
        $mock->method('getSimilarGames')->willReturn([]);
        $mock->method('getPopularGames')->willReturn($games);
        $mock->method('getUserRecommendations')->willReturn($games);
        // No interactions — empty array
        $mock->method('getUserInteractions')->willReturn([]);

        $this->app->instance(FlaskApiService::class, $mock);
    }

    // -----------------------------------------------------------------------
    // Preservation Property 1: Paid game with empty $interactedIds shows Buy button
    // -----------------------------------------------------------------------

    /**
     * Preservation: game card for a paid game (price_final > 0) with NO interactions
     * ($interactedIds = []) must render data-action="buy".
     *
     * Observed baseline: Buy button is always shown for paid games when
     * $interactedIds is empty (default behavior).
     * This must be preserved after the fix.
     *
     * Validates: Requirements 3.7, 3.8
     */
    public function test_paid_game_with_no_interactions_shows_buy_button(): void
    {
        $user = User::factory()->create();
        $game = $this->paidGame(appId: 100, price: 19.99);

        $this->mockApiWithNoInteractions($game);

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Preservation: Buy button must still be present for non-interacted paid game
        $this->assertStringContainsString(
            'data-action="buy"',
            $html,
            'PRESERVATION FAILURE: game card for non-interacted paid game (app_id=100, '
            . 'price_final=19.99) with $interactedIds=[] does NOT contain '
            . 'data-action="buy". The Buy button must still be shown for games '
            . 'the user has not interacted with (Req 3.7, 3.8).'
        );
    }

    /**
     * Preservation: game card for a paid game must NOT show "In Library" badge
     * when $interactedIds is empty.
     *
     * Validates: Requirements 3.7, 3.8
     */
    public function test_paid_game_with_no_interactions_does_not_show_in_library(): void
    {
        $user = User::factory()->create();
        $game = $this->paidGame(appId: 101, price: 29.99);

        $this->mockApiWithNoInteractions($game);

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Preservation: "In Library" badge must NOT appear for non-interacted game
        $this->assertStringNotContainsString(
            'In Library',
            $html,
            'PRESERVATION FAILURE: game card for non-interacted paid game (app_id=101) '
            . 'with $interactedIds=[] shows "In Library" badge. This badge should only '
            . 'appear for games the user has interacted with (Req 3.7, 3.8).'
        );
    }

    // -----------------------------------------------------------------------
    // Preservation Property 2: Free game with empty $interactedIds shows Play button
    // -----------------------------------------------------------------------

    /**
     * Preservation: game card for a free game (price_final == 0) with NO interactions
     * ($interactedIds = []) must render data-action="play".
     *
     * Observed baseline: Play button is always shown for free games when
     * $interactedIds is empty (default behavior).
     * This must be preserved after the fix.
     *
     * Validates: Requirements 3.7, 3.8
     */
    public function test_free_game_with_no_interactions_shows_play_button(): void
    {
        $user = User::factory()->create();
        $game = $this->freeGame(appId: 200);

        $this->mockApiWithNoInteractions($game);

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Preservation: Play button must still be present for non-interacted free game
        $this->assertStringContainsString(
            'data-action="play"',
            $html,
            'PRESERVATION FAILURE: game card for non-interacted free game (app_id=200, '
            . 'price_final=0.0) with $interactedIds=[] does NOT contain '
            . 'data-action="play". The Play button must still be shown for free games '
            . 'the user has not interacted with (Req 3.7, 3.8).'
        );
    }

    /**
     * Preservation: game card for a free game must NOT show "In Library" badge
     * when $interactedIds is empty.
     *
     * Validates: Requirements 3.7, 3.8
     */
    public function test_free_game_with_no_interactions_does_not_show_in_library(): void
    {
        $user = User::factory()->create();
        $game = $this->freeGame(appId: 201);

        $this->mockApiWithNoInteractions($game);

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Preservation: "In Library" badge must NOT appear for non-interacted game
        $this->assertStringNotContainsString(
            'In Library',
            $html,
            'PRESERVATION FAILURE: game card for non-interacted free game (app_id=201) '
            . 'with $interactedIds=[] shows "In Library" badge. This badge should only '
            . 'appear for games the user has interacted with (Req 3.7, 3.8).'
        );
    }

    // -----------------------------------------------------------------------
    // Preservation Property 3: Multiple games — only non-interacted show buttons
    // -----------------------------------------------------------------------

    /**
     * Preservation: when multiple games are shown and none are interacted with,
     * all paid games show Buy button and all free games show Play button.
     *
     * Validates: Requirements 3.7, 3.8
     */
    public function test_multiple_non_interacted_games_all_show_action_buttons(): void
    {
        $user = User::factory()->create();

        $paidGame = $this->paidGame(appId: 300, price: 14.99);
        $freeGame = $this->freeGame(appId: 400);

        $this->mockApiWithMultipleGamesNoInteractions([$paidGame, $freeGame]);

        $response = $this->actingAs($user)->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Both action buttons must be present (no interactions)
        $this->assertStringContainsString(
            'data-action="buy"',
            $html,
            'PRESERVATION FAILURE: paid game (app_id=300) with no interactions '
            . 'does not show Buy button when multiple games are rendered.'
        );

        $this->assertStringContainsString(
            'data-action="play"',
            $html,
            'PRESERVATION FAILURE: free game (app_id=400) with no interactions '
            . 'does not show Play button when multiple games are rendered.'
        );

        // "In Library" must NOT appear for any non-interacted game
        $this->assertStringNotContainsString(
            'In Library',
            $html,
            'PRESERVATION FAILURE: "In Library" badge appears for non-interacted '
            . 'games when $interactedIds=[].'
        );
    }

    // -----------------------------------------------------------------------
    // Preservation Property 4: Guest user sees login link (not Buy/Play button)
    // -----------------------------------------------------------------------

    /**
     * Preservation: guest user (not authenticated) sees a login link instead
     * of the Buy/Play button. This behavior must be preserved after the fix.
     *
     * Validates: Requirements 3.7
     */
    public function test_guest_user_sees_login_link_for_paid_game(): void
    {
        $game = $this->paidGame(appId: 500, price: 9.99);

        $mock = $this->createMock(FlaskApiService::class);
        $mock->method('getGameDetails')->willReturn($game);
        $mock->method('getSimilarGames')->willReturn([]);
        $mock->method('getPopularGames')->willReturn([$game]);
        $mock->method('getUserRecommendations')->willReturn([$game]);
        $mock->method('getUserInteractions')->willReturn([]);
        $this->app->instance(FlaskApiService::class, $mock);

        // Guest (not authenticated)
        $response = $this->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Guest sees a login href (rendered URL), not a button with data-action
        $this->assertStringContainsString(
            '/login',
            $html,
            'PRESERVATION FAILURE: guest user does not see login link for paid game.'
        );
        // Guest must NOT see a data-action button (that is for authenticated users)
        $this->assertStringNotContainsString(
            'data-action="buy"',
            $html,
            'PRESERVATION FAILURE: guest user sees data-action="buy" button instead of login link.'
        );
    }

    /**
     * Preservation: guest user sees a login link for free games too.
     *
     * Validates: Requirements 3.7
     */
    public function test_guest_user_sees_login_link_for_free_game(): void
    {
        $game = $this->freeGame(appId: 600);

        $mock = $this->createMock(FlaskApiService::class);
        $mock->method('getGameDetails')->willReturn($game);
        $mock->method('getSimilarGames')->willReturn([]);
        $mock->method('getPopularGames')->willReturn([$game]);
        $mock->method('getUserRecommendations')->willReturn([$game]);
        $mock->method('getUserInteractions')->willReturn([]);
        $this->app->instance(FlaskApiService::class, $mock);

        // Guest (not authenticated)
        $response = $this->get('/');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Guest sees a login href (rendered URL), not a button with data-action
        $this->assertStringContainsString(
            '/login',
            $html,
            'PRESERVATION FAILURE: guest user does not see login link for free game.'
        );
        // Guest must NOT see a data-action button (that is for authenticated users)
        $this->assertStringNotContainsString(
            'data-action="play"',
            $html,
            'PRESERVATION FAILURE: guest user sees data-action="play" button instead of login link.'
        );
    }
}
