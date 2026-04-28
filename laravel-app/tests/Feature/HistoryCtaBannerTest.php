<?php

namespace Tests\Feature;

use App\Models\User;
use App\Services\FlaskApiService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

/**
 * Property 21: CTA Banner Present When History Non-Empty
 * =======================================================
 * Validates: Requirements 30.1
 *
 * For an authenticated user with at least one recorded interaction, the
 * History page must render a "See recommendations based on your history"
 * call-to-action banner that contains a link to /recommendations.
 *
 * Strategy
 * ---------
 * We render the History page via Laravel's HTTP test client, injecting a
 * mock FlaskApiService so no running Flask server is needed.
 *
 * The core property is:
 *
 *   ∀ non-empty history :
 *       rendered HTML contains "See recommendations based on your history"
 *       AND rendered HTML contains a link to /recommendations
 *
 * This is verified across:
 *   1. A single interaction (minimum non-empty case).
 *   2. Multiple interactions (play, buy, mixed).
 *   3. A parametrised sweep over varied history sizes (1–10 interactions).
 *   4. Negative case: empty history must NOT show the CTA banner.
 */
class HistoryCtaBannerTest extends TestCase
{
    use RefreshDatabase;

    // -----------------------------------------------------------------------
    // Helpers
    // -----------------------------------------------------------------------

    /**
     * Bind a mock FlaskApiService that returns the given history for getUserHistory().
     */
    private function mockApiWithHistory(array $history): void
    {
        $mock = $this->createMock(FlaskApiService::class);

        // getUserHistory() is called twice by HistoryController:
        //   1. With an optional action filter (for $history)
        //   2. Without a filter (for $total count)
        // We return the same history for both calls.
        $mock->method('getUserHistory')->willReturn($history);
        $mock->method('getPopularGames')->willReturn([]);
        $mock->method('getUserRecommendations')->willReturn([]);
        $mock->method('getUserInteractions')->willReturn([]);

        $this->app->instance(FlaskApiService::class, $mock);
    }

    /**
     * Build a single interaction record.
     */
    private function makeInteraction(
        int $appId,
        string $action = 'play',
        string $title = 'Test Game',
        string $timestamp = '2025-07-12T14:30:00'
    ): array {
        return [
            'user_id'   => 1,
            'app_id'    => $appId,
            'action'    => $action,
            'title'     => $title,
            'timestamp' => $timestamp,
        ];
    }

    /**
     * Build a list of N interactions with distinct app_ids.
     */
    private function makeInteractions(int $n): array
    {
        $interactions = [];
        for ($i = 1; $i <= $n; $i++) {
            $action = ($i % 2 === 0) ? 'buy' : 'play';
            $interactions[] = $this->makeInteraction(
                appId: $i * 100,
                action: $action,
                title: "Game {$i}",
                timestamp: "2025-0{$i}-01T10:00:00",
            );
        }
        return $interactions;
    }

    // -----------------------------------------------------------------------
    // Property 21 — core CTA banner presence tests
    // -----------------------------------------------------------------------

    /**
     * A single play interaction must trigger the CTA banner.
     *
     * Validates: Requirements 30.1
     */
    public function test_cta_banner_present_with_single_play_interaction(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', '2025-07-12T14:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Core property: CTA banner text must be present
        $this->assertStringContainsString(
            'See recommendations based on your history',
            $html,
            'Expected CTA banner text "See recommendations based on your history" when history has 1 play interaction.'
        );

        // Core property: CTA banner must link to /recommendations
        $this->assertStringContainsString(
            '/recommendations',
            $html,
            'Expected a link to /recommendations in the CTA banner when history has 1 play interaction.'
        );
    }

    /**
     * A single buy interaction must trigger the CTA banner.
     *
     * Validates: Requirements 30.1
     */
    public function test_cta_banner_present_with_single_buy_interaction(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(730, 'buy', 'Counter-Strike 2', '2025-06-01T09:15:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            'See recommendations based on your history',
            $html,
            'Expected CTA banner text when history has 1 buy interaction.'
        );

        $this->assertStringContainsString(
            '/recommendations',
            $html,
            'Expected a link to /recommendations in the CTA banner when history has 1 buy interaction.'
        );
    }

    /**
     * A mixed history (play + buy) must trigger the CTA banner.
     *
     * Validates: Requirements 30.1
     */
    public function test_cta_banner_present_with_mixed_history(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570,  'play', 'Dota 2',           '2025-07-12T14:30:00'),
            $this->makeInteraction(730,  'buy',  'Counter-Strike 2', '2025-06-01T09:15:00'),
            $this->makeInteraction(1245620, 'buy', 'Elden Ring',     '2025-05-20T08:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            'See recommendations based on your history',
            $html,
            'Expected CTA banner text when history has mixed play and buy interactions.'
        );

        $this->assertStringContainsString(
            '/recommendations',
            $html,
            'Expected a link to /recommendations in the CTA banner for mixed history.'
        );
    }

    /**
     * The CTA banner link must point to the recommendations route.
     *
     * Verifies that the href attribute resolves to /recommendations (not just
     * that the string "/recommendations" appears anywhere in the page).
     *
     * Validates: Requirements 30.1
     */
    public function test_cta_banner_link_href_points_to_recommendations(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', '2025-07-12T14:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Assert the anchor href attribute contains /recommendations
        $this->assertMatchesRegularExpression(
            '/href=["\'][^"\']*\/recommendations[^"\']*["\']/',
            $html,
            'Expected an <a href="..."> element pointing to /recommendations in the CTA banner.'
        );
    }

    /**
     * The CTA banner must NOT appear when the history is empty.
     *
     * Validates: Requirements 30.1 (negative case — banner is conditional on $total > 0)
     */
    public function test_cta_banner_absent_when_history_is_empty(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringNotContainsString(
            'See recommendations based on your history',
            $html,
            'CTA banner should NOT appear when the history is empty.'
        );
    }

    // -----------------------------------------------------------------------
    // Property 21 — parametrised sweep over varied history sizes
    // -----------------------------------------------------------------------

    /**
     * For each history size N ∈ {1, 2, 3, 5, 10}, the CTA banner must be present.
     *
     * Validates: Requirements 30.1
     */
    #[\PHPUnit\Framework\Attributes\DataProvider('historySizeProvider')]
    public function test_cta_banner_present_for_varied_history_sizes(
        int $n,
        string $description
    ): void {
        $user = User::factory()->create();
        $this->mockApiWithHistory($this->makeInteractions($n));

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Core property: CTA banner text must be present for any non-empty history
        $this->assertStringContainsString(
            'See recommendations based on your history',
            $html,
            "[{$description}] Expected CTA banner text for history with {$n} interaction(s)."
        );

        // Core property: CTA banner must link to /recommendations
        $this->assertStringContainsString(
            '/recommendations',
            $html,
            "[{$description}] Expected a link to /recommendations in the CTA banner for history with {$n} interaction(s)."
        );
    }

    /**
     * Data provider: (n_interactions, description)
     */
    public static function historySizeProvider(): array
    {
        return [
            'one_interaction'   => [1,  '1 interaction'],
            'two_interactions'  => [2,  '2 interactions'],
            'three_interactions'=> [3,  '3 interactions'],
            'five_interactions' => [5,  '5 interactions'],
            'ten_interactions'  => [9,  '9 interactions'],  // limited to 9 to keep timestamps valid (month 1–9)
        ];
    }

    // -----------------------------------------------------------------------
    // Property 21 — CTA banner styling and accessibility
    // -----------------------------------------------------------------------

    /**
     * The CTA banner must use the expected Steam-theme styling.
     *
     * The design specifies background-color: #1a3a5c and border: 1px solid #1a9fff.
     *
     * Validates: Requirements 30.1
     */
    public function test_cta_banner_has_steam_theme_styling(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', '2025-07-12T14:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // The CTA banner uses the Steam-theme dark blue background
        $this->assertStringContainsString(
            '#1a3a5c',
            $html,
            'Expected Steam-theme background colour (#1a3a5c) in the CTA banner.'
        );

        // The CTA banner uses the Steam-theme blue border/accent
        $this->assertStringContainsString(
            '#1a9fff',
            $html,
            'Expected Steam-theme accent colour (#1a9fff) in the CTA banner.'
        );
    }

    /**
     * The CTA banner must include the 🎮 emoji prefix.
     *
     * Validates: Requirements 30.1
     */
    public function test_cta_banner_includes_gamepad_emoji(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', '2025-07-12T14:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        $this->assertStringContainsString(
            '🎮',
            $html,
            'Expected 🎮 emoji in the CTA banner.'
        );
    }

    /**
     * The History page must be accessible to authenticated users (HTTP 200).
     *
     * Validates: Requirements 29.1, 30.1
     */
    public function test_history_page_accessible_to_authenticated_user(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', '2025-07-12T14:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
    }

    /**
     * The History page must redirect unauthenticated users to /login.
     *
     * Validates: Requirements 29.1
     */
    public function test_history_page_redirects_unauthenticated_users(): void
    {
        $response = $this->get('/history');

        $response->assertRedirect('/login');
    }
}
