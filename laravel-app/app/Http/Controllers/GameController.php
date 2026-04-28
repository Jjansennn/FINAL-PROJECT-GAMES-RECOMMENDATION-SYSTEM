<?php

namespace App\Http\Controllers;

use App\Services\FlaskApiService;
use Illuminate\Http\Request;

class GameController extends Controller
{
    public function __construct(private FlaskApiService $api) {}

    /**
     * Display a game's detail page.
     * Full implementation (fetching from Flask API) comes in task 24.2.
     */
    public function show(Request $request, int $app_id)
    {
        $game         = $this->api->getGameDetails($app_id);
        $similarGames = $this->api->getSimilarGames($app_id);

        if (empty($game)) {
            abort(404, 'Game not found.');
        }

        return view('games.show', [
            'game'         => $game,
            'similarGames' => $similarGames,
        ]);
    }

    /**
     * Display game search results.
     * Full implementation (fetching from Flask API) comes in task 24.4.
     */
    public function search(Request $request)
    {
        $query   = $request->query('q', '');
        $results = $query ? $this->api->searchGames($query) : [];

        return view('games.search', [
            'query'   => $query,
            'results' => $results,
        ]);
    }
}
