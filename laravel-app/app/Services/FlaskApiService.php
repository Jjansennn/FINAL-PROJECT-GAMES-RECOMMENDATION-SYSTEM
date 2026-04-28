<?php

namespace App\Services;

use Illuminate\Support\Facades\Http;
use Illuminate\Http\Client\ConnectionException;

class FlaskApiService
{
    private string $baseUrl;
    private int $timeout = 10;

    public function __construct()
    {
        $this->baseUrl = env('FLASK_API_URL', 'http://localhost:5000');
    }

    /**
     * Fetch the top popular games from the Flask API.
     *
     * Does NOT flash an error on failure — popular games are a best-effort
     * display on the homepage and the empty-message on the game grid is
     * sufficient feedback for the user.
     *
     * @return array
     */
    public function getPopularGames(): array
    {
        try {
            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/recommend/popular");

            if (! $response->successful()) {
                return [];
            }

            return $response->json('data', []);
        } catch (\Exception $e) {
            return [];
        }
    }

    /**
     * Fetch details for a specific game by its app ID.
     *
     * @param  int  $appId
     * @return array
     */
    public function getGameDetails(int $appId): array
    {
        try {
            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/games/{$appId}");

            if (! $response->successful()) {
                $this->flashUnavailable();
                return [];
            }

            return $response->json('data', []);
        } catch (ConnectionException $e) {
            $this->flashUnavailable();
            return [];
        } catch (\Exception $e) {
            $this->flashUnavailable();
            return [];
        }
    }

    /**
     * Fetch games similar to the given app ID.
     *
     * @param  int  $appId
     * @return array
     */
    public function getSimilarGames(int $appId): array
    {
        try {
            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/recommend/game/{$appId}");

            if (! $response->successful()) {
                $this->flashUnavailable();
                return [];
            }

            return $response->json('data', []);
        } catch (ConnectionException $e) {
            $this->flashUnavailable();
            return [];
        } catch (\Exception $e) {
            $this->flashUnavailable();
            return [];
        }
    }

    /**
     * Fetch personalised recommendations for a given user ID.
     *
     * Does NOT flash an error on failure — the RecommendationController
     * handles fallback display logic itself when recommendations are empty.
     *
     * @param  int  $userId
     * @return array
     */
    public function getUserRecommendations(int $userId): array
    {
        try {
            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/recommend/user/{$userId}");

            if (! $response->successful()) {
                return [];
            }

            return $response->json('data', []);
        } catch (ConnectionException $e) {
            return [];
        } catch (\Exception $e) {
            return [];
        }
    }

    /**
     * Search for games matching the given query string.
     *
     * @param  string  $query
     * @return array
     */
    public function searchGames(string $query): array
    {
        try {
            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/games/search", ['q' => $query]);

            if (! $response->successful()) {
                $this->flashUnavailable();
                return [];
            }

            return $response->json('data', []);
        } catch (ConnectionException $e) {
            $this->flashUnavailable();
            return [];
        } catch (\Exception $e) {
            $this->flashUnavailable();
            return [];
        }
    }

    /**
     * Browse games by filter (free|top|new) or by category tag.
     *
     * Pass either $filter or $category — not both. If both are provided,
     * $filter takes precedence.
     *
     * @param  string|null  $filter    One of: free, top, new
     * @param  string|null  $category  A tag/genre string
     * @return array
     */
    public function browseGames(?string $filter = null, ?string $category = null): array
    {
        try {
            $params = [];
            if ($filter !== null && $filter !== '') {
                $params['filter'] = $filter;
            } elseif ($category !== null && $category !== '') {
                $params['category'] = $category;
            }

            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/games/browse", $params);

            if (! $response->successful()) {
                $this->flashUnavailable();
                return [];
            }

            return $response->json('data', []);
        } catch (ConnectionException $e) {
            $this->flashUnavailable();
            return [];
        } catch (\Exception $e) {
            $this->flashUnavailable();
            return [];
        }
    }

    /**
     * Fetch all unique game categories (tags) with per-tag counts.
     *
     * @return array  List of {"tag": string, "count": int} objects
     */
    public function getCategories(): array
    {
        try {
            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/games/categories");

            if (! $response->successful()) {
                $this->flashUnavailable();
                return [];
            }

            return $response->json('data', []);
        } catch (ConnectionException $e) {
            $this->flashUnavailable();
            return [];
        } catch (\Exception $e) {
            $this->flashUnavailable();
            return [];
        }
    }

    /**
     * Record a play or buy interaction for a user.
     *
     * POSTs {user_id, app_id, action} to POST /interactions.
     * Returns the recorded interaction data on success, or [] on failure.
     * Errors are not flashed — the caller is responsible for error handling.
     *
     * @param  int     $userId
     * @param  int     $appId
     * @param  string  $action  One of: play, buy
     * @return array
     */
    public function recordInteraction(int $userId, int $appId, string $action): array
    {
        try {
            $response = Http::timeout($this->timeout)
                ->post("{$this->baseUrl}/interactions", [
                    'user_id' => $userId,
                    'app_id'  => $appId,
                    'action'  => $action,
                ]);

            if (! $response->successful()) {
                return [];
            }

            return $response->json('data', []);
        } catch (\Exception $e) {
            return [];
        }
    }

    /**
     * Fetch all recorded interactions for a given user.
     *
     * @param  int|null  $userId
     * @return array
     */
    public function getUserInteractions(?int $userId): array
    {
        if ($userId === null) {
            return [];
        }

        try {
            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/interactions/{$userId}");

            if (! $response->successful()) {
                return [];
            }

            return $response->json('data', []);
        } catch (\Exception $e) {
            return [];
        }
    }

    /**
     * Fetch the interaction history for a given user, optionally filtered by action.
     *
     * @param  int          $userId
     * @param  string|null  $action  One of: play, buy — or null/'' for all
     * @return array
     */
    public function getUserHistory(int $userId, ?string $action = null): array
    {
        try {
            $params = [];
            if ($action !== null && $action !== '') {
                $params['action'] = $action;
            }

            $response = Http::timeout($this->timeout)
                ->get("{$this->baseUrl}/interactions/{$userId}", $params);

            if (! $response->successful()) {
                session()->flash('error', 'Your history is temporarily unavailable. Please try again later.');
                return [];
            }

            return $response->json('data', []);
        } catch (ConnectionException $e) {
            session()->flash('error', 'Your history is temporarily unavailable. Please try again later.');
            return [];
        } catch (\Exception $e) {
            session()->flash('error', 'Your history is temporarily unavailable. Please try again later.');
            return [];
        }
    }

    /**
     * Flash an error message indicating the recommendations service is unavailable.
     *
     * @return void
     */
    private function flashUnavailable(): void
    {
        session()->flash('error', 'Recommendations are temporarily unavailable.');
    }
}
