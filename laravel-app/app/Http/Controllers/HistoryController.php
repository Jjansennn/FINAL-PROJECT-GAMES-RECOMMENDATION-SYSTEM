<?php

namespace App\Http\Controllers;

use App\Services\FlaskApiService;
use Illuminate\Http\Request;

class HistoryController extends Controller
{
    public function __construct(private FlaskApiService $api) {}

    /**
     * Display the authenticated user's game interaction history.
     */
    public function index(Request $request)
    {
        $userId = auth()->id();
        $action = $request->query('action', '');

        // Fetch filtered history (or all if no action filter)
        if ($action !== '') {
            $history = $this->api->getUserHistory($userId, $action);
        } else {
            $history = $this->api->getUserHistory($userId);
        }

        // Fetch unfiltered total count via a separate call (no action filter)
        $allHistory = $this->api->getUserHistory($userId);
        $total = count($allHistory);

        $activeFilter = ($action === '') ? 'all' : $action;

        return view('history.index', compact('history', 'total', 'activeFilter'));
    }
}
