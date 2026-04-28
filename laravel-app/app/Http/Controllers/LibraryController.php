<?php

namespace App\Http\Controllers;

use App\Services\FlaskApiService;
use Illuminate\Support\Facades\Auth;

class LibraryController extends Controller
{
    public function __construct(private FlaskApiService $api) {}

    public function index()
    {
        $interactions = $this->api->getUserInteractions(Auth::id()) ?? [];

        // Extract unique app_ids from all interactions (buy and play)
        $appIds = collect($interactions)
            ->pluck('app_id')
            ->unique()
            ->values()
            ->all();

        // Fetch game details for each app_id, skip if empty
        $libraryGames = [];
        foreach ($appIds as $appId) {
            $game = $this->api->getGameDetails($appId);
            if (!empty($game)) {
                $libraryGames[] = $game;
            }
        }

        return view('library.index', compact('libraryGames'));
    }
}
