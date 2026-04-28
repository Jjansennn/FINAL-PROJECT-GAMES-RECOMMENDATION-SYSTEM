<?php

namespace App\Http\Controllers;

use App\Services\FlaskApiService;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;

class BrowseController extends Controller
{
    private const VALID_TABS = ['free', 'top', 'new', 'category'];

    public function __construct(private FlaskApiService $api) {}

    /**
     * Display the Browse page.
     *
     * Supports four tabs driven by the `tab` query param (default: 'top'):
     *   - top      : top games by recommendation count
     *   - free     : free-to-play games sorted by positive ratio
     *   - new      : newest releases
     *   - category : browse by genre/tag; requires `category` param for results
     *
     * @param  \Illuminate\Http\Request  $request
     * @return \Illuminate\View\View
     */
    public function index(Request $request)
    {
        $tab      = $request->query('tab', 'top');
        $category = $request->query('category', '');

        // Sanitise tab value — fall back to 'top' for unknown values
        $activeTab = in_array($tab, self::VALID_TABS, true) ? $tab : 'top';

        $games      = [];
        $categories = [];

        if ($activeTab === 'category') {
            // Always load the category list for the dropdown
            $categories = $this->api->getCategories();

            // Only fetch games when a category has been selected
            if ($category !== '') {
                $games = $this->api->browseGames(null, $category);
            }
        } else {
            $games = $this->api->browseGames($activeTab);
        }

        // Count interactions for the authenticated user so the view can show
        // the "play or buy games" onboarding banner when the count is zero.
        $interactionCount = 0;
        $interactedIds    = [];
        if (Auth::check()) {
            $interactions     = $this->api->getUserInteractions(Auth::id());
            $interactionCount = count($interactions);
            $interactedIds    = collect($interactions)->pluck('app_id')->filter()->unique()->values()->all();
        }

        return view('browse.index', compact(
            'games',
            'categories',
            'activeTab',
            'category',
            'interactionCount',
            'interactedIds'
        ));
    }
}
