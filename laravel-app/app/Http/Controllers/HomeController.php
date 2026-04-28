<?php

namespace App\Http\Controllers;

use App\Services\FlaskApiService;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;

class HomeController extends Controller
{
    public function __construct(private FlaskApiService $api) {}

    /**
     * Display the homepage with popular games.
     * Full implementation (fetching from Flask API) comes in task 24.1.
     */
    public function index(Request $request)
    {
        $popularGames = $this->api->getPopularGames();

        $interactedIds = [];
        if (Auth::check()) {
            $interactions  = $this->api->getUserInteractions(Auth::id());
            $interactedIds = collect($interactions)->pluck('app_id')->filter()->unique()->values()->all();
        }

        return view('home', [
            'popularGames'  => $popularGames,
            'interactedIds' => $interactedIds,
        ]);
    }
}
