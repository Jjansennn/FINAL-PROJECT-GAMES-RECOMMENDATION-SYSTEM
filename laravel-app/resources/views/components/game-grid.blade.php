@props([
    'games'       => [],
    'loading'     => false,
    'skeletonCount' => 12,
    'emptyMessage'  => 'No recommendations found.',
    'emptySubtext'  => 'Try browsing popular games or searching for something specific.',
    'interactedIds' => [],
])

@if ($loading)
    {{-- Skeleton grid --}}
    <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4"
         aria-label="Loading games" aria-busy="true">
        @for ($i = 0; $i < $skeletonCount; $i++)
            <x-game-card :loading="true" />
        @endfor
    </div>
@elseif (empty($games))
    {{-- Empty state --}}
    <div class="flex flex-col items-center justify-center py-20 text-center" role="status">
        <svg class="h-16 w-16 mb-4 opacity-30" fill="none" stroke="currentColor" viewBox="0 0 24 24"
             aria-hidden="true" style="color: var(--text-dim);">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                  d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
        </svg>
        <p class="text-lg font-semibold" style="color: var(--text-primary);">{{ $emptyMessage }}</p>
        <p class="mt-1 text-sm" style="color: var(--text-dim);">{{ $emptySubtext }}</p>
        <a href="{{ route('home') }}"
           class="mt-6 px-5 py-2 rounded text-sm font-medium transition-colors duration-150"
           style="background-color: #1a9fff; color: #ffffff;"
           onmouseover="this.style.backgroundColor='#66c0f4'"
           onmouseout="this.style.backgroundColor='#1a9fff'">
            Back to Home
        </a>
    </div>
@else
    {{-- Game grid --}}
    <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4"
         aria-label="Games list">
        @foreach ($games as $game)
            <x-game-card :game="$game" :interacted-ids="$interactedIds" />
        @endforeach
    </div>
@endif
