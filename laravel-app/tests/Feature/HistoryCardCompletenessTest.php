<?php

namespace Tests\Feature;

use App\Models\User;
use App\Services\FlaskApiService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

/**
 * Property 19: History Card Completeness
 * =======================================
 * Validates: Requirements 29.4
 *
 * For a non-empty interaction history, every rendered history card must contain:
 *   - The game title
 *   - An action badge showing "Played" (for action="play") or "Bought" (for action="buy")
 *   - A formatted timestamp (human-readable, not raw ISO 8601)
 *   - A link to /games/{app_id}
 *
 * Strategy
 * ---------
 * We render the history page via Laravel's HTTP test client, injecting a mock
 * FlaskApiService so no running Flask server is needed.
 *
 * The core property is verified across multiple interaction history scenarios
 * using PHPUnit data providers:
 *   - Single play interaction
 *   - Single buy interaction
 *   - Mixed play and buy interactions
 *   - Multiple interactions with different app_ids
 *   - Interactions with various ISO 8601 timestamp formats
 */
class HistoryCardCompletenessTest extends TestCase
{
    use RefreshDatabase;

    // -----------------------------------------------------------------------
    // Helpers
    // -----------------------------------------------------------------------

    /**
     * Build a mock FlaskApiService that returns the given history for getUserHistory().
     */
    private function mockApiWithHistory(array $history): void
    {
        $mock = $this->createMock(FlaskApiService::class);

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
        string $action,
        string $title,
        string $timestamp
    ): array {
        return [
            'user_id'   => 1,
            'app_id'    => $appId,
            'action'    => $action,
            'title'     => $title,
            'timestamp' => $timestamp,
        ];
    }

    // -----------------------------------------------------------------------
    // Property 19 — core completeness check via data provider
    // -----------------------------------------------------------------------

    /**
     * For each history scenario, every rendered card must contain:
     *   - The game title
     *   - The correct action badge ("Played" or "Bought")
     *   - A human-readable timestamp (not raw ISO 8601)
     *   - A link to /games/{app_id}
     *
     * Validates: Requirements 29.4
     */
    #[\PHPUnit\Framework\Attributes\DataProvider('historyProvider')]
    public function test_every_history_card_contains_required_elements(
        array $history,
        string $description
    ): void {
        $user = User::factory()->create();
        $this->mockApiWithHistory($history);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        foreach ($history as $item) {
            $appId     = $item['app_id'];
            $title     = $item['title'];
            $action    = $item['action'];
            $timestamp = $item['timestamp'];

            // 1. Game title must appear in the rendered HTML.
            //    Blade HTML-encodes special characters using htmlspecialchars with ENT_QUOTES,
            //    which encodes apostrophes as &#039; (not &apos;).
            //    We use the same encoding to match what Blade outputs.
            $encodedTitle = htmlspecialchars($title, ENT_QUOTES, 'UTF-8');
            $this->assertStringContainsString(
                $encodedTitle,
                $html,
                "[{$description}] Expected game title \"{$title}\" (encoded: \"{$encodedTitle}\") in rendered HTML for app_id={$appId}."
            );

            // 2. Action badge: "Played" for action="play", "Bought" for action="buy".
            //    The view uses distinct badge background colours:
            //      play  → #0d2a30 (teal background)
            //      buy   → #0d1f3c (blue background)
            //    We assert the correct badge colour is present in the HTML.
            $expectedBadgeLabel = ($action === 'play') ? 'Played' : 'Bought';
            $expectedBadgeBg    = ($action === 'play') ? '#0d2a30' : '#0d1f3c';
            $this->assertStringContainsString(
                $expectedBadgeLabel,
                $html,
                "[{$description}] Expected badge label \"{$expectedBadgeLabel}\" for action=\"{$action}\" (app_id={$appId})."
            );
            $this->assertStringContainsString(
                $expectedBadgeBg,
                $html,
                "[{$description}] Expected badge background colour \"{$expectedBadgeBg}\" for action=\"{$action}\" (app_id={$appId})."
            );

            // 3. Link to /games/{app_id} must be present
            $this->assertStringContainsString(
                "/games/{$appId}",
                $html,
                "[{$description}] Expected link \"/games/{$appId}\" in rendered HTML."
            );

            // 4. Timestamp must be human-readable (not raw ISO 8601).
            //    The view formats timestamps as "d M Y, H:i" (e.g., "12 Jul 2025, 14:30").
            //    We assert the raw ISO 8601 string does NOT appear verbatim, and that
            //    a formatted date component (a 4-digit year) IS present.
            $this->assertStringNotContainsString(
                $timestamp,
                $html,
                "[{$description}] Raw ISO 8601 timestamp \"{$timestamp}\" should not appear verbatim in rendered HTML."
            );

            // Extract the year from the timestamp and assert it appears in the HTML
            $year = substr($timestamp, 0, 4);
            $this->assertMatchesRegularExpression(
                '/\d{2} [A-Za-z]{3} ' . $year . '/',
                $html,
                "[{$description}] Expected a human-readable date (e.g., \"12 Jul {$year}\") in rendered HTML for app_id={$appId}."
            );
        }
    }

    /**
     * Data provider: various non-empty interaction history scenarios.
     *
     * Each entry is [history_array, description_string].
     */
    public static function historyProvider(): array
    {
        return [
            'single_play_interaction' => [
                [
                    [
                        'user_id'   => 1,
                        'app_id'    => 570,
                        'action'    => 'play',
                        'title'     => 'Dota 2',
                        'timestamp' => '2025-07-12T14:30:00',
                    ],
                ],
                'single play interaction',
            ],

            'single_buy_interaction' => [
                [
                    [
                        'user_id'   => 1,
                        'app_id'    => 730,
                        'action'    => 'buy',
                        'title'     => 'Counter-Strike 2',
                        'timestamp' => '2025-06-01T09:15:00',
                    ],
                ],
                'single buy interaction',
            ],

            'mixed_play_and_buy' => [
                [
                    [
                        'user_id'   => 1,
                        'app_id'    => 570,
                        'action'    => 'play',
                        'title'     => 'Dota 2',
                        'timestamp' => '2025-07-12T14:30:00',
                    ],
                    [
                        'user_id'   => 1,
                        'app_id'    => 730,
                        'action'    => 'buy',
                        'title'     => 'Counter-Strike 2',
                        'timestamp' => '2025-06-01T09:15:00',
                    ],
                ],
                'mixed play and buy interactions',
            ],

            'multiple_play_interactions' => [
                [
                    [
                        'user_id'   => 2,
                        'app_id'    => 440,
                        'action'    => 'play',
                        'title'     => 'Team Fortress 2',
                        'timestamp' => '2024-12-25T20:00:00',
                    ],
                    [
                        'user_id'   => 2,
                        'app_id'    => 570,
                        'action'    => 'play',
                        'title'     => 'Dota 2',
                        'timestamp' => '2024-11-10T18:45:00',
                    ],
                    [
                        'user_id'   => 2,
                        'app_id'    => 1091500,
                        'action'    => 'play',
                        'title'     => 'Cyberpunk 2077',
                        'timestamp' => '2024-10-05T22:30:00',
                    ],
                ],
                'multiple play interactions with different app_ids',
            ],

            'multiple_buy_interactions' => [
                [
                    [
                        'user_id'   => 3,
                        'app_id'    => 1245620,
                        'action'    => 'buy',
                        'title'     => 'Elden Ring',
                        'timestamp' => '2025-01-15T11:00:00',
                    ],
                    [
                        'user_id'   => 3,
                        'app_id'    => 1086940,
                        'action'    => 'buy',
                        'title'     => 'Baldur\'s Gate 3',
                        'timestamp' => '2025-02-20T16:30:00',
                    ],
                ],
                'multiple buy interactions',
            ],

            'mixed_large_history' => [
                [
                    [
                        'user_id'   => 4,
                        'app_id'    => 570,
                        'action'    => 'play',
                        'title'     => 'Dota 2',
                        'timestamp' => '2025-07-01T10:00:00',
                    ],
                    [
                        'user_id'   => 4,
                        'app_id'    => 730,
                        'action'    => 'buy',
                        'title'     => 'Counter-Strike 2',
                        'timestamp' => '2025-06-15T12:00:00',
                    ],
                    [
                        'user_id'   => 4,
                        'app_id'    => 440,
                        'action'    => 'play',
                        'title'     => 'Team Fortress 2',
                        'timestamp' => '2025-05-20T08:30:00',
                    ],
                    [
                        'user_id'   => 4,
                        'app_id'    => 1245620,
                        'action'    => 'buy',
                        'title'     => 'Elden Ring',
                        'timestamp' => '2025-04-10T19:45:00',
                    ],
                ],
                'large mixed history with 4 interactions',
            ],

            'timestamp_with_milliseconds' => [
                [
                    [
                        'user_id'   => 5,
                        'app_id'    => 292030,
                        'action'    => 'play',
                        'title'     => 'The Witcher 3',
                        'timestamp' => '2025-03-08T07:22:45.123456',
                    ],
                ],
                'timestamp with milliseconds',
            ],

            'timestamp_with_utc_offset' => [
                [
                    [
                        'user_id'   => 6,
                        'app_id'    => 1091500,
                        'action'    => 'buy',
                        'title'     => 'Cyberpunk 2077',
                        'timestamp' => '2025-08-01T00:00:00+00:00',
                    ],
                ],
                'timestamp with UTC offset',
            ],
        ];
    }

    // -----------------------------------------------------------------------
    // Property 19 — action badge mapping correctness
    // -----------------------------------------------------------------------

    /**
     * "play" action must render a "Played" badge in the card area.
     *
     * The navigation always contains "Played" and "Bought" as filter tab labels,
     * so we verify the badge appears in the card section by checking the badge
     * colour style that is unique to "Played" cards (#57cbde / #0d2a30).
     *
     * Validates: Requirements 29.4
     */
    public function test_play_action_renders_played_badge_not_bought(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', '2025-07-12T14:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // The "Played" badge uses a teal colour (#57cbde) unique to play actions
        $this->assertStringContainsString(
            '#57cbde',
            $html,
            'Expected teal badge colour (#57cbde) for action="play".'
        );

        // The "Bought" badge uses a blue colour (#1a9fff) unique to buy actions
        // For a play-only history, the blue badge colour should NOT appear in the card area.
        // We verify by checking the badge background colour #0d2a30 (play) is present
        // and #0d1f3c (buy) is absent.
        $this->assertStringContainsString(
            '#0d2a30',
            $html,
            'Expected play badge background (#0d2a30) for action="play".'
        );
        $this->assertStringNotContainsString(
            '#0d1f3c',
            $html,
            'Unexpected buy badge background (#0d1f3c) when action="play".'
        );
    }

    /**
     * "buy" action must render a "Bought" badge in the card area.
     *
     * Validates: Requirements 29.4
     */
    public function test_buy_action_renders_bought_badge_not_played(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(730, 'buy', 'Counter-Strike 2', '2025-06-01T09:15:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // The "Bought" badge uses a blue colour (#1a9fff) unique to buy actions
        $this->assertStringContainsString(
            '#0d1f3c',
            $html,
            'Expected buy badge background (#0d1f3c) for action="buy".'
        );

        // The "Played" badge uses a teal colour (#57cbde) unique to play actions
        $this->assertStringNotContainsString(
            '#0d2a30',
            $html,
            'Unexpected play badge background (#0d2a30) when action="buy".'
        );
    }

    // -----------------------------------------------------------------------
    // Property 19 — game link correctness
    // -----------------------------------------------------------------------

    /**
     * Each history card must contain a link to /games/{app_id}.
     *
     * Validates: Requirements 29.4
     */
    public function test_history_card_contains_link_to_game_detail_page(): void
    {
        $user = User::factory()->create();
        $appId = 1245620;
        $this->mockApiWithHistory([
            $this->makeInteraction($appId, 'play', 'Elden Ring', '2025-01-15T11:00:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $response->assertSee("/games/{$appId}", escape: false);
    }

    /**
     * Multiple cards each link to their own /games/{app_id}.
     *
     * Validates: Requirements 29.4
     */
    public function test_each_history_card_links_to_its_own_game_detail_page(): void
    {
        $user = User::factory()->create();
        $interactions = [
            $this->makeInteraction(570,     'play', 'Dota 2',           '2025-07-01T10:00:00'),
            $this->makeInteraction(730,     'buy',  'Counter-Strike 2', '2025-06-15T12:00:00'),
            $this->makeInteraction(1245620, 'play', 'Elden Ring',       '2025-05-20T08:30:00'),
        ];
        $this->mockApiWithHistory($interactions);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        foreach ($interactions as $item) {
            $this->assertStringContainsString(
                "/games/{$item['app_id']}",
                $html,
                "Expected link \"/games/{$item['app_id']}\" for game \"{$item['title']}\"."
            );
        }
    }

    // -----------------------------------------------------------------------
    // Property 19 — timestamp formatting
    // -----------------------------------------------------------------------

    /**
     * Timestamps must be formatted as human-readable dates, not raw ISO 8601.
     *
     * Validates: Requirements 29.4
     */
    public function test_timestamp_is_formatted_not_raw_iso8601(): void
    {
        $user = User::factory()->create();
        $rawTimestamp = '2025-07-12T14:30:00';
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', $rawTimestamp),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // Raw ISO 8601 string must NOT appear verbatim
        $this->assertStringNotContainsString(
            $rawTimestamp,
            $html,
            'Raw ISO 8601 timestamp should not appear verbatim in rendered HTML.'
        );

        // A human-readable date format must appear (e.g., "12 Jul 2025")
        $this->assertMatchesRegularExpression(
            '/\d{2} [A-Za-z]{3} 2025/',
            $html,
            'Expected a human-readable date format (e.g., "12 Jul 2025") in rendered HTML.'
        );
    }

    /**
     * Timestamps must include a time component (HH:MM).
     *
     * Validates: Requirements 29.4
     */
    public function test_formatted_timestamp_includes_time_component(): void
    {
        $user = User::factory()->create();
        $this->mockApiWithHistory([
            $this->makeInteraction(570, 'play', 'Dota 2', '2025-07-12T14:30:00'),
        ]);

        $response = $this->actingAs($user)->get('/history');

        $response->assertStatus(200);
        $html = $response->getContent();

        // The view formats as "d M Y, H:i" — assert HH:MM pattern is present
        $this->assertMatchesRegularExpression(
            '/\d{2}:\d{2}/',
            $html,
            'Expected a time component (HH:MM) in the formatted timestamp.'
        );
    }
}
