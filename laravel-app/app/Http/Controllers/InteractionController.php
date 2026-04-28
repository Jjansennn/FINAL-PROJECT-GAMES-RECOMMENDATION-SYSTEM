<?php

namespace App\Http\Controllers;

use App\Services\FlaskApiService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

class InteractionController extends Controller
{
    public function __construct(private FlaskApiService $api) {}

    /**
     * Record a play or buy interaction for the authenticated user.
     *
     * Expects JSON body: { "app_id": int, "action": "play"|"buy" }
     *
     * @param  Request  $request
     * @return JsonResponse
     */
    public function store(Request $request): JsonResponse
    {
        $validated = $request->validate([
            'app_id' => ['required', 'integer'],
            'action' => ['required', 'string', 'in:play,buy'],
        ]);

        $result = $this->api->recordInteraction(
            auth()->id(),
            (int) $validated['app_id'],
            $validated['action']
        );

        if (empty($result)) {
            return response()->json([
                'status'  => 'error',
                'message' => 'Could not record interaction. Please try again.',
            ], 500);
        }

        return response()->json([
            'status' => 'success',
            'data'   => $result,
        ]);
    }
}
