# Rule 05 — Performance budget

Goal: an idle desktop costs (almost) nothing. Effects run on the GPU, only when
something changes, and only over the area that needs them.

## 1. Hard rules

- **Idle = idle.** When nothing on screen changes, our code causes no repaints,
  timers, or shader work. This is the exit gate of Phase 2 and stays true after it.
- No CPU blur of screen content. No periodic screenshots or GPU readback to fake blur.
- No polling at high frequency. Use signals and events. Every timer that serves a
  real function is cleaned up (`AGENT/rules/04-code.md` §2).
- No infinite or looping animations or shaders while the UI is static.
- No nested blur, and no two extensions blurring the same surface. Reuse textures
  where the pipeline allows.
- Static blur is cached. Invalidate it only on wallpaper, monitor geometry, scale,
  or relevant parameter change.
- Dynamic blur is opt-in, limited to small regions (popups, Quick Settings while
  open), downsampled, and must not show stale frames.
- Maximized, tiled, and fullscreen windows get reduced effects (no radius/shadow
  work they don't need). Fullscreen apps and games get no extra work from us.
- Resource use stays flat. RAM and VRAM must not grow across repeated open/close
  or enable/disable cycles.

## 2. Effects per surface (default = Balanced)

| Surface | Default | Optional (High) |
|---|---|---|
| Dock / top panel | Static blur + tint + border | Small-region dynamic blur |
| Quick Settings | Static frosted or tint | Dynamic blur while open |
| Notifications | Tint / static blur | Dynamic blur |
| Launcher / Overview | Static blur | Morphing animation |
| Window frame | Radius + light shadow | Gradient border |
| IDE / browser content | Opaque | — |
| Terminal | Opaque, or alpha by choice | Blur if cheap enough |
| Maximized / fullscreen | Minimal | Per profile |

## 3. Quality profiles

| | Eco | Balanced (default) | High |
|---|---|---|---|
| Static blur | Light or off | On | On |
| Dynamic blur | Off | Popups only | Selected regions |
| Refraction | Off | Off | Experimental |
| Shadow | Light | Medium | Medium |
| Animation | Short, simple | Full basic set | + morphing |
| Wallpaper palette | On event | On event | On event |

Automatic switching (battery, GPU load) is optional. Manual selection comes first.
If you add auto-switching, use thresholds with hysteresis, and no heavy monitoring
just to tune visuals.

## 4. Acceptance numbers (starting point; calibrate after the Phase 0 baseline)

| Metric | Target |
|---|---|
| Frame budget | 16.67 ms @ 60 Hz, 8.33 ms @ 120 Hz, compositor included |
| Median & p95 frame time | Not worse than baseline by > 10 % in the same scenario |
| Dropped frames | Report the count; compare with baseline |
| Idle CPU/GPU | ≈ baseline |
| RAM/VRAM | No growth over cycles |
| Power | Relative to baseline, same conditions; no notable drain at idle |

If the baseline itself misses refresh rate, compare relative to it. Don't treat
the absolute numbers as promises. FPS from a single app is not proof of
compositor performance.

## 5. Evidence

Any claim like "faster", "cheaper", or "no idle cost" needs an A/B run (same
wallpaper, monitors, power profile, workload), saved to `docs/benchmarks/` with
date, versions, scenario, samples, and tool. Tools: Sysprof, `intel_gpu_top`
(may need perms; ask), `pidstat`, Looking Glass, `journalctl`. No numbers, no claim.
