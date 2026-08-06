<script lang="ts">
    import MapView from "$lib/components/MapView.svelte"; 
    import MapLegend from "$lib/components/MapLegend.svelte";
    import RoutePanel from "$lib/components/RoutePanel.svelte";
    import StatGrid from "$lib/components/StatGrid.svelte";
    import SurfaceMix from "$lib/components/SurfaceMix.svelte";
    import ElevationProfile from "$lib/components/ElevationProfile.svelte";
    import { ask } from "$lib/core/engine";
    import { presets } from "$lib/core/presets";
    import { parseAnalyseRequest, parseRouteRequest } from "$lib/core/request";
    import type { ColourMode, Route, Waypoint } from "$lib/core/types";

    let waypoints = $state<Waypoint[]>([]);
    let sunPenalty = $state(4);
    let roadPenalty = $state(2.2);
    let paceFactor = $state(1);
    let maxSac = $state(2);

    // Elevation disabled without a reachable terrain model
    const withElevation = false;
    let showCanopy = $state(false);
    let showLandmarks = $state(false);
    let mode = $state<ColourMode>("exposure");


    let route = $state<Route | null>(null);
    let hovered = $state<number | null>(null); 
    let busy = $state(false);
    let failure = $state<string | null>(null);

    // The engine takes its time on the 1st trace, it has an interpreter to start and
    // a network to fetch. Saying where it is beats a spinner that could mean anything
    let progress = $state<string | null>(null);


    // Managed in $effect so the previous object URL gets revoked on route change
    let gpxHref = $state<string | null>(null);


    $effect(() =>
    {
        const current = route;
        if (!current)
        {
            gpxHref = null;
            return;
        }


        const url = URL.createObjectURL(new Blob([current.gpx], { type: "application/gpx+xml" }));
        gpxHref = url;


        return () =>
        {
            URL.revokeObjectURL(url);
        }; 
    });


    const slug = $derived(
        (route?.name ?? "boucle")
            .toLowerCase()
            .normalize("NFD")
            .replace(/\p{Diacritic}/gu, "")  
            .replace(/[^a-z0-9]+/g, "-")
            .replace(/^-|-$/g, "")
    );


    function addWaypoint(lat: number, lon: number, name?: string)
    {
        // A repere brings its own name, a bare click on the map doesn't
        waypoints.push({ name: name || `Point ${waypoints.length + 1}`, lat, lon });
    }


    async function importTrace(document: string)
    {
        const checked = parseAnalyseRequest({ gpx: document, paceFactor, withElevation });
        if ("error" in checked)
        {
            failure = checked.error;
            return;
        }
        await send(checked.value as unknown as Record<string, unknown>);
    }


    async function trace()
    {
        const checked = parseRouteRequest({ waypoints, sunPenalty, roadPenalty, paceFactor,
                                            maxSac, withElevation });
        if ("error" in checked)
        {
            failure = checked.error;
            return;
        }
        await send(checked.value as unknown as Record<string, unknown>);
    }


    async function send(payload: Record<string, unknown>)
    {
        busy = true;
        failure = null;
        hovered = null;


        try
        {
            route = (await ask(payload, (stage, detail) =>
            {
                progress = detail ?? stage;
            })) as Route;
        }
        catch (cause)
        {
            failure = cause instanceof Error ? cause.message : "le moteur a renonce";
            route = null;
        }
        finally
        {
            busy = false;
        }
    }
</script>

<svelte:head>
    <title>Ma trace, routage pondéré par l'ombre</title>
</svelte:head>

<main>
    <div class="grid">
        <RoutePanel
            {presets}
            bind:waypoints
            bind:sunPenalty
            bind:roadPenalty
            bind:paceFactor
            bind:maxSac
            {busy}
            onsubmit={trace}
            onimport={importTrace}
        />

        <div class="stage">
            <MapView {route} {waypoints} {hovered} {showCanopy} {showLandmarks} {mode}
                     onpick={addWaypoint} />

            {#if route}
                <MapLegend {route} bind:mode bind:showCanopy bind:showLandmarks />
            {/if}


            {#if busy && progress}
                <p class="progress">{progress}</p>
            {/if}

            {#if failure}
                <p class="failure">{failure}</p>
            {/if}

            {#if route}
                <StatGrid stats={route.stats} />
                {#if route.stats.has_elevation}
                    <ElevationProfile {route} {hovered} onhover={(i) => (hovered = i)} />
                {:else}
                    <p class="missing">
                        Pas de dénivelé ni de durée : ils demandent un modèle de terrain
                        qu'un navigateur ne peut pas atteindre. Les modèles ouverts
                        mesurent la cime des arbres, ce qui majore le D+ de moitié sous
                        couvert. <code>python3 -m cli.generate</code> les calcule.
                    </p>
                {/if}

                <div class="tail">   
                    <SurfaceMix {route} />

                    <section class="panel">
                        <h2>Emporter</h2>
                        {#if gpxHref}
                            <a class="download" href={gpxHref} download="{slug}.gpx">
                                Télécharger le GPX
                                <small>{route.points.length} points</small>
                            </a>
                        {/if}


                        <h2 class="second">À savoir</h2>
                        <ul class="notes">
                            <li>
                                <strong>Le balisage ne suit pas le GPX</strong>
                                <span>Le tracé emprunte le réseau OpenStreetMap, pas
                                      forcément un itinéraire balisé. Naviguez au GPS.</span>
                            </li>
                            <li>
                                <strong>L'ombre est une approximation</strong>
                                <span>Elle vient des polygones forestiers d'OSM, pas d'une densité de canopée ni de la course du soleil. Une futaie et une coupe rase comptent pareil.</span>
                            </li>
                            {#if route.stats.has_elevation}
                                <li>
                                    <strong>Le dénivelé est estimé</strong>
                                    <span>Modèle de terrain EU-DEM 25 m, dont la précision se dégrade justement sous couvert dense et en forte pente, là où ce tracé vous emmène. Comptez une marge de l'ordre de 10 %.</span>
                                </li>
                            {/if}
                            <li>
                                <strong>Graphe</strong>
                                <span>{route.stats.nodes.toLocaleString("fr-FR")} noeuds, {route.stats.edges.toLocaleString("fr-FR")} arêtes, {route.stats.clearings} clairières découpées dans la canopée.</span>
                            </li>
                        </ul>
                    </section>
                </div>
            {/if}
        </div>
    </div>
</main>

<style>
    main
    {
        max-width: 1500px;
        margin: 0 auto;
        padding: var(--spacing-xl) var(--spacing-lg) var(--spacing-3xl);
    }


    .grid
    {
        display: grid; 
        grid-template-columns: minmax(300px, 380px) 1fr;
        gap: var(--spacing-lg);
        align-items: start;
    }


    @media (max-width: 1000px)
    {
        .grid
        {
            grid-template-columns: 1fr;
        }
    }


    .stage
    {
        display: flex;
        flex-direction: column;
        gap: var(--spacing-lg);
        min-width: 0;
    }


    .tail
    {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
        gap: var(--spacing-lg);
        align-items: start;
    }


    .panel
    {
        display: flex;
        flex-direction: column;
        gap: var(--spacing-md);  
        padding: var(--spacing-lg);
        border: var(--border-width) solid var(--colour-border);
        border-radius: var(--radius-lg);
        background: var(--colour-bg-surface);
    }


    h2
    {
        margin: 0;
        font-size: var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        letter-spacing: var(--letter-spacing-wide);
        text-transform: uppercase;
        color: var(--colour-text-secondary);
    }


    h2.second
    {
        margin-top: var(--spacing-sm);
        padding-top: var(--spacing-md);
        border-top: var(--border-width) solid var(--colour-border);
    }


    .download
    {
        display: flex;
        align-items: baseline;
        justify-content: space-between;
        gap: var(--spacing-md);
        padding: var(--spacing-base);
        text-decoration: none;
        font-weight: var(--font-weight-semibold);
        font-size: var(--font-size-sm);
        color: var(--colour-text-inverse);
        background: var(--colour-success);
        border-radius: var(--radius-md);
        transition: filter var(--transition-fast);
    }


    .download:hover
    {
        filter: brightness(1.1);
    }


    .download small
    {
        font-family: var(--font-mono);
        font-weight: var(--font-weight-regular);
        opacity: 0.8;
    }


    .notes
    {
        display: flex;
        flex-direction: column;
        gap: var(--spacing-md);
        margin: 0;
        padding: 0;
        list-style: none;
    }


    .notes li
    {
        padding-left: var(--spacing-md);
        border-left: var(--border-width-thick) solid var(--colour-border);
    }


    .notes strong
    {
        display: block;
        font-size: var(--font-size-sm);
        color: var(--colour-text-primary);
    }


    .notes span
    {
        font-size: var(--font-size-xs);
        line-height: var(--line-height-normal);
        color: var(--colour-text-muted);
    } 


    .failure
    {
        margin: 0;
        padding: var(--spacing-base);
        border-left: var(--border-width-thick) solid var(--colour-danger);
        background: var(--colour-danger-muted);
        border-radius: var(--radius-md);
        font-size: var(--font-size-sm);
        color: var(--colour-text-primary);
    }

    .progress
    {
        margin: 0;
        padding: var(--spacing-base);
        border-left: var(--border-width-thick) solid var(--colour-accent);
        background: var(--colour-bg-surface-raised);
        border-radius: var(--radius-md);
        font-size: var(--font-size-sm);
        color: var(--colour-text-secondary);
    }

    .missing
    {
        margin: 0;
        padding: var(--spacing-base);
        background: var(--colour-bg-surface-raised);
        border-radius: var(--radius-md);
        font-size: var(--font-size-sm);
        line-height: var(--line-height-relaxed);
        color: var(--colour-text-secondary);
    }

    .missing code
    {
        font-family: var(--font-mono);
        font-size: var(--font-size-xs);
        color: var(--colour-text-primary);
    }
</style>
