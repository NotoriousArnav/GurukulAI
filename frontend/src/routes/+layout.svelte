<script lang="ts">
	import 'katex/dist/katex.min.css';
	import '../app.css';
	import { onMount } from 'svelte';
	import { loadAuthFromStorage } from '#lib/auth';
	import { initTheme } from '#lib/theme';

	let { children } = $props();

	onMount(() => {
		loadAuthFromStorage();
		initTheme();
	});
</script>

<svelte:head>
	<title>Gurukul AI</title>
	<meta name="description" content="Gurukul AI — your AI study companion." />
</svelte:head>

{@render children()}
