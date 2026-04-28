@props(['disabled' => false])

<input @disabled($disabled) {{ $attributes->merge(['class' => 'border-gray-600 bg-[#316282] text-white placeholder-gray-400 focus:border-[#1a9fff] focus:ring-[#1a9fff] rounded-md shadow-sm', 'style' => 'background-color: var(--bg-card); border-color: var(--border-color); color: var(--text-primary);']) }}>
