<!DOCTYPE html>
<html lang="{{ str_replace('_', '-', app()->getLocale()) }}">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <meta name="csrf-token" content="{{ csrf_token() }}">

        <title>{{ config('app.name', 'GameHub') }}</title>

        <!-- Fonts -->
        <link rel="preconnect" href="https://fonts.bunny.net">
        <link href="https://fonts.bunny.net/css?family=figtree:400,500,600&display=swap" rel="stylesheet" />

        <!-- Anti-FOUT: Apply theme before render to prevent flash of wrong theme -->
        <script>
            (function() {
                try {
                    var theme = localStorage.getItem('gamehub-theme') || 'dark';
                    document.documentElement.classList.add(theme);
                } catch(e) {}
            })();
        </script>

        <!-- Scripts -->
        @vite(['resources/css/app.css', 'resources/js/app.js'])
    </head>
    <body class="font-sans antialiased" style="background-color: var(--bg-primary);">
        <div class="min-h-screen flex flex-col sm:justify-center items-center pt-6 sm:pt-0" style="background-color: var(--bg-primary);">
            <div>
                <a href="/">
                    <x-application-logo class="w-20 h-20 fill-current" style="color: #1a9fff;" />
                </a>
            </div>

            <div class="w-full sm:max-w-md mt-6 px-6 py-4 overflow-hidden sm:rounded-lg shadow-lg" style="background-color: var(--bg-card); border: 1px solid var(--border-color);">
                {{ $slot }}
            </div>
        </div>
    </body>
</html>
