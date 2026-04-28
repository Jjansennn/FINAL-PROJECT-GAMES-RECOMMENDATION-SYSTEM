<?php

namespace App\Http\Controllers;

use App\Services\FlaskApiService;
use Illuminate\Http\Request;

class RecommendationController extends Controller
{
    public function __construct(private FlaskApiService $api) {}

    /**
     * Display the personalised recommendations page for the authenticated user.
     * Uses the authenticated user's ID to fetch hybrid recommendations from the
     * Flask API, falling back to popular games if the service is unavailable.
     * Always fetches fresh data (no caching) to reflect latest interactions.
     */
    public function index(Request $request)
    {
        /** @var \App\Models\User $user */
        $user = $request->user();

        // Fetch interaction count to drive the activity label / prompt
        $interactions     = $this->api->getUserInteractions((int) $user->id);
        $interactionCount = count($interactions);
        $interactedIds    = collect($interactions)->pluck('app_id')->filter()->unique()->values()->all();

        $recommendations = $this->api->getUserRecommendations((int) $user->id);
        $isPersonalised = !empty($recommendations);

        // If personalised recs failed, try popular games as fallback
        $fallbackGames = [];
        if (empty($recommendations)) {
            $fallbackGames = $this->api->getPopularGames();
        }

        // Clear any stale error flash from previous pages — this page
        // handles its own unavailability state via $fallbackGames.
        session()->forget('error');

        return view('recommendations.index', [
            'recommendations'  => $recommendations,
            'fallbackGames'    => $fallbackGames,
            'isPersonalised'   => $isPersonalised,
            'interactionCount' => $interactionCount,
            'interactedIds'    => $interactedIds,
        ]);
    }
}
