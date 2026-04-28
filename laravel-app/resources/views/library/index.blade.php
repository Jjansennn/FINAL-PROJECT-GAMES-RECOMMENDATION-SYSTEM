<x-app-layout>
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">

        {{-- Page header --}}
        <div class="mb-8">
            <h1 class="text-3xl font-bold mb-1" style="color: var(--text-primary);">My Library</h1>
            <p class="text-sm" style="color: var(--text-dim);">
                Games you have bought or played — all in one place.
            </p>
        </div>

        @php
            $libraryAppIds = collect($libraryGames)->pluck('app_id')->filter()->values()->all();
        @endphp

        <x-game-grid
            :games="$libraryGames"
            :interacted-ids="$libraryAppIds"
            empty-message="Your library is empty."
            empty-subtext="Buy or play games to add them to your library." />

    </div>
</x-app-layout>
