import { useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph2D, { type ForceGraphMethods, type NodeObject, type LinkObject } from 'react-force-graph-2d'
import type { GraphResponse, StorySummary } from './api'
import { fill } from './format'
import { useT } from './i18n'

type N = {
  id: string
  kind: 'asset' | 'story' | 'item'
  label: string
  title: string
  score: number | null
  likelihood: number | null
  kev: boolean
  degree: number
  itemKind?: string
}
type L = { source: string | Node; target: string | Node }
type Node = NodeObject<N>
type Link = LinkObject<N, L>

type Props = {
  graph: GraphResponse
  rows: StorySummary[]
  selected: string | null
  onSelect: (id: string) => void
}

const COLORS = {
  ice: '#f0f4f8',
  iceDim: 'rgba(240,244,248,0.55)',
  teal: '#34d1bf',
  tealSoft: 'rgba(52,209,191,0.28)',
  navy: '#1b3a5a',
  amber: '#f5b84a',
  red: '#ff6b6b',
  line: 'rgba(240,244,248,0.16)',
  lineHot: 'rgba(52,209,191,0.75)',
  ground: '#07111d',
}
const ITEM_COLOR: Record<string, string> = { advisory: COLORS.teal, poc: COLORS.amber, kev: COLORS.red }
const still = matchMedia('(prefers-reduced-motion: reduce)').matches

function likelihoodColor(p: number) {
  const a = [0x1b, 0x3a, 0x5a]
  const b = [0x34, 0xd1, 0xbf]
  const c = a.map((v, i) => Math.round(v + (b[i] - v) * Math.min(1, Math.max(0, p))))
  return `rgb(${c.join(',')})`
}

function idOf(end: string | Node): string {
  return typeof end === 'string' ? end : end.id
}

export default function ThreatMap({ graph, rows, selected, onSelect }: Props) {
  const { t } = useT()
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<HTMLDivElement>(null)
  const fg = useRef<ForceGraphMethods<Node, L> | undefined>(undefined)
  const [size, setSize] = useState({ w: 600, h: 420 })
  const [hover, setHover] = useState<string | null>(null)
  const prev = useRef(new Map<string, Node>())
  const fittedKey = useRef('')
  const tick = useRef(0)

  useEffect(() => {
    const el = stage.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // keep a soft pulse alive after the force layout cools (glow / rings)
  useEffect(() => {
    if (still) return
    let raf = 0
    let last = 0
    const loop = (now: number) => {
      if (now - last > 32) {
        last = now
        tick.current = now
        // force-graph paints only while the engine runs; refresh keeps glow/pulse alive
        ;(fg.current as unknown as { refresh?: () => void } | undefined)?.refresh?.()
      }
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [])

  const data = useMemo(() => {
    const like = new Map(rows.map((r) => [r.id, r.score.likelihood]))
    const parent = new Map(graph.edges.map((e) => [e.source, e.target]))
    const kev = new Set(graph.nodes.filter((n) => n.label.startsWith('kev:')).map((n) => parent.get(n.id)))
    const degree = new Map<string, number>()
    for (const e of graph.edges) {
      degree.set(e.source, (degree.get(e.source) ?? 0) + 1)
      degree.set(e.target, (degree.get(e.target) ?? 0) + 1)
    }
    const nodes: Node[] = graph.nodes.map((n) => {
      const old = prev.current.get(n.id)
      const anchor = old ?? prev.current.get(parent.get(n.id) ?? '')
      return {
        id: n.id,
        kind: n.kind,
        label: n.kind === 'story' ? n.id : n.label,
        title: n.label,
        score: n.score,
        likelihood: like.get(n.id) ?? null,
        kev: kev.has(n.id),
        degree: degree.get(n.id) ?? 0,
        itemKind: n.kind === 'item' ? n.label.split(':')[0] : undefined,
        ...(anchor ? { x: anchor.x, y: anchor.y, vx: old?.vx ?? 0, vy: old?.vy ?? 0 } : {}),
      }
    })
    prev.current = new Map(nodes.map((n) => [n.id, n]))
    return { nodes, links: graph.edges.map((e) => ({ ...e })) }
  }, [graph, rows])

  const maxScore = useMemo(
    () => Math.max(...data.nodes.map((n) => (n.kind === 'story' ? (n.score ?? 0) : 0)), 1e-12),
    [data],
  )

  const neighbors = useMemo(() => {
    const m = new Map<string, Set<string>>()
    const add = (a: string, b: string) => {
      if (!m.has(a)) m.set(a, new Set())
      m.get(a)!.add(b)
    }
    for (const e of data.links) {
      add(e.source, e.target)
      add(e.target, e.source)
    }
    return m
  }, [data])

  const focus = hover ?? selected
  const focusSet = useMemo(() => {
    if (!focus) return null
    const set = new Set<string>([focus])
    for (const n of neighbors.get(focus) ?? []) set.add(n)
    return set
  }, [focus, neighbors])

  useEffect(() => {
    const g = fg.current
    if (!g) return
    g.d3Force('link')?.distance((l: { source: Node; target: Node }) => {
      const kinds = new Set([l.source.kind, l.target.kind])
      if (kinds.has('item')) return 18
      if (kinds.has('asset') && kinds.has('story')) return 72
      return 42
    })
    g.d3Force('charge')?.strength((n: Node) => (n.kind === 'asset' ? -1200 : n.kind === 'story' ? -140 : -12))
  }, [data.nodes.length])

  const stories = data.nodes.filter((n) => n.kind === 'story').length
  const assets = data.nodes.filter((n) => n.kind === 'asset').length
  const sparse = stories + assets <= 18

  return (
    <div className="map" ref={box}>
      <div className="relative min-h-0 w-full flex-1" ref={stage}>
        <div role="img" aria-label={fill(t('map.aria'), { stories, assets })} className="h-full w-full">
          <ForceGraph2D<N, L>
            ref={fg}
            graphData={data}
            width={size.w}
            height={size.h}
            backgroundColor="rgba(0,0,0,0)"
            linkColor={() => 'rgba(0,0,0,0)'}
            linkWidth={0}
            linkDirectionalParticles={still ? 0 : 2}
            linkDirectionalParticleWidth={(l) => {
              const hot = focusSet && (focusSet.has(idOf(l.source)) || focusSet.has(idOf(l.target)))
              return hot ? 3.2 : 1.6
            }}
            linkDirectionalParticleSpeed={0.0055}
            linkDirectionalParticleColor={() => COLORS.teal}
            linkCanvasObjectMode={() => 'replace'}
            linkCanvasObject={(link, ctx) => drawLink(link as Link, ctx, focusSet, tick.current)}
            cooldownTicks={still ? 0 : 240}
            warmupTicks={still ? 140 : 0}
            enableNodeDrag={!still}
            onRenderFramePre={(ctx, globalScale) => paintStage(ctx, size.w, size.h, globalScale, tick.current)}
            onEngineStop={() => {
              const key = `${fingerprint(data)}|${size.w}x${size.h}`
              if (fittedKey.current === key) return
              fittedKey.current = key
              fg.current?.zoomToFit(still ? 0 : 480, sparse ? 64 : 48)
            }}
            nodeLabel={(n) =>
              n.kind === 'story' ? `${n.id} — ${n.title}` : n.kind === 'item' ? t(`kind.${n.itemKind}`, n.title) : n.label
            }
            onNodeClick={(n) => n.kind === 'story' && onSelect(n.id)}
            onNodeHover={(n) => setHover(n?.id ?? null)}
            nodeCanvasObject={(n, ctx, scale) =>
              drawNode(n, ctx, scale, {
                selected: n.id === selected,
                dim: focusSet !== null && !focusSet.has(n.id),
                hot: focusSet?.has(n.id) ?? false,
                sparse,
                maxScore,
                now: tick.current,
              })
            }
            nodePointerAreaPaint={(n, color, ctx) => {
              ctx.fillStyle = color
              ctx.beginPath()
              ctx.arc(n.x ?? 0, n.y ?? 0, radius(n, maxScore) + 5, 0, 2 * Math.PI)
              ctx.fill()
            }}
          />
        </div>
        <p className="pointer-events-none absolute top-3 right-3 z-1 m-0 rounded-full border border-line bg-[rgb(7_17_29/0.78)] px-3 py-1 text-[11.5px] text-ice-2 shadow-[0_0_24px_rgb(52_209_191/0.12)] backdrop-blur-[10px]">
          {t('map.hint')}
        </p>
      </div>
      <ul
        className="small muted m-0 flex shrink-0 list-none flex-wrap gap-x-3.5 gap-y-1.5 border-t border-line bg-[rgb(7_17_29/0.55)] px-3.5 py-2.5 [&>li]:inline-flex [&>li]:items-center [&>li]:gap-1.5"
        aria-hidden="true"
      >
        <li>
          <span className="inline-block size-[9px] rounded-[50%] shadow-[0_0_8px_rgb(52_209_191/0.7)]" style={{ background: COLORS.teal }} />
          {t('map.likely')}
        </li>
        <li>
          <span className="inline-block size-[9px] rounded-[50%]" style={{ background: COLORS.navy, outline: `1px solid ${COLORS.teal}` }} />
          {t('map.unlikely')}
        </li>
        <li>
          <span className="inline-block size-[9px] rounded-[50%] shadow-[0_0_8px_rgb(255_107_107/0.55)]" style={{ background: COLORS.red }} />
          {t('map.kev')}
        </li>
        <li>
          <span className="inline-block size-[9px] rounded-[50%] border-[1.5px] border-ice bg-ground" />
          {t('map.asset')}
        </li>
        <li>
          <span className="inline-block size-[7px] rounded-[50%]" style={{ background: COLORS.amber }} />
          {t('map.poc')}
        </li>
      </ul>
    </div>
  )
}

function fingerprint(data: { nodes: Node[] }) {
  return data.nodes
    .map((n) => n.id)
    .sort()
    .join('|')
}

function radius(n: Node, maxScore: number) {
  if (n.kind === 'asset') return 12 + Math.min(7, Math.sqrt(n.degree) * 2.2)
  if (n.kind === 'item') return 2.8
  const rel = Math.sqrt(Math.max(0, n.score ?? 0) / maxScore)
  return 7 + rel * 13
}

function paintStage(ctx: CanvasRenderingContext2D, w: number, h: number, scale: number, now: number) {
  const g = ctx.createRadialGradient(w * 0.5, h * 0.42, 8, w * 0.5, h * 0.42, Math.max(w, h) * 0.62)
  g.addColorStop(0, 'rgba(52,209,191,0.10)')
  g.addColorStop(0.45, 'rgba(27,58,90,0.18)')
  g.addColorStop(1, 'rgba(7,17,29,0)')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, w, h)

  // faint tactical grid in screen space
  ctx.save()
  ctx.strokeStyle = 'rgba(52,209,191,0.05)'
  ctx.lineWidth = 1
  const step = 28 * Math.max(1, scale * 0.35)
  for (let x = 0; x < w; x += step) {
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, h)
    ctx.stroke()
  }
  for (let y = 0; y < h; y += step) {
    ctx.beginPath()
    ctx.moveTo(0, y)
    ctx.lineTo(w, y)
    ctx.stroke()
  }

  if (!still) {
    const sweep = ((now / 9000) % 1) * Math.PI * 2
    const cx = w * 0.72
    const cy = h * 0.28
    const rg = ctx.createConicGradient(sweep, cx, cy)
    rg.addColorStop(0, 'rgba(52,209,191,0.14)')
    rg.addColorStop(0.12, 'rgba(52,209,191,0.03)')
    rg.addColorStop(0.25, 'rgba(52,209,191,0)')
    rg.addColorStop(1, 'rgba(52,209,191,0)')
    ctx.fillStyle = rg
    ctx.beginPath()
    ctx.arc(cx, cy, Math.min(w, h) * 0.38, 0, Math.PI * 2)
    ctx.fill()
  }
  ctx.restore()
}

function drawLink(link: Link, ctx: CanvasRenderingContext2D, focusSet: Set<string> | null, now: number) {
  const a = link.source as Node
  const b = link.target as Node
  if (typeof a !== 'object' || typeof b !== 'object') return
  const x1 = a.x ?? 0
  const y1 = a.y ?? 0
  const x2 = b.x ?? 0
  const y2 = b.y ?? 0
  const hot = focusSet !== null && (focusSet.has(a.id) || focusSet.has(b.id))
  const dim = focusSet !== null && !hot
  const itemEdge = a.kind === 'item' || b.kind === 'item'
  ctx.save()
  ctx.globalAlpha = dim ? 0.12 : hot ? 1 : 0.7
  ctx.lineCap = 'round'
  // outer glow
  ctx.beginPath()
  ctx.moveTo(x1, y1)
  ctx.lineTo(x2, y2)
  ctx.strokeStyle = hot ? 'rgba(52,209,191,0.35)' : 'rgba(52,209,191,0.12)'
  ctx.lineWidth = hot ? 6.5 : itemEdge ? 2.2 : 3.5
  ctx.stroke()
  // core
  ctx.beginPath()
  ctx.moveTo(x1, y1)
  ctx.lineTo(x2, y2)
  ctx.strokeStyle = hot ? COLORS.lineHot : COLORS.line
  ctx.lineWidth = hot ? 2.2 : itemEdge ? 0.9 : 1.5
  ctx.stroke()
  if (hot && !still) {
    const u = (now / 1200) % 1
    const px = x1 + (x2 - x1) * u
    const py = y1 + (y2 - y1) * u
    ctx.beginPath()
    ctx.arc(px, py, 2.4, 0, Math.PI * 2)
    ctx.fillStyle = COLORS.ice
    ctx.shadowColor = COLORS.teal
    ctx.shadowBlur = 12
    ctx.fill()
  }
  ctx.restore()
}

function drawNode(
  n: Node,
  ctx: CanvasRenderingContext2D,
  scale: number,
  opts: { selected: boolean; dim: boolean; hot: boolean; sparse: boolean; maxScore: number; now: number },
) {
  const x = n.x ?? 0
  const y = n.y ?? 0
  const r = radius(n, opts.maxScore)
  const pulse = still ? 0 : (Math.sin(opts.now / 420 + (n.id.length % 7)) + 1) / 2
  ctx.save()
  ctx.globalAlpha = opts.dim ? 0.22 : 1

  if (n.kind === 'asset' || n.kind === 'story') {
    const glowR = r + (8 + pulse * 10) / scale
    const glow = ctx.createRadialGradient(x, y, r * 0.2, x, y, glowR)
    const tone = n.kev ? '255,107,107' : '52,209,191'
    glow.addColorStop(0, `rgba(${tone},${opts.selected || opts.hot ? 0.35 : 0.16 + pulse * 0.1})`)
    glow.addColorStop(1, `rgba(${tone},0)`)
    ctx.fillStyle = glow
    ctx.beginPath()
    ctx.arc(x, y, glowR, 0, Math.PI * 2)
    ctx.fill()
  }

  if ((opts.selected || opts.hot) && n.kind === 'story' && !still) {
    ctx.beginPath()
    ctx.arc(x, y, r + (6 + pulse * 8) / scale, 0, Math.PI * 2)
    ctx.strokeStyle = `rgba(240,244,248,${0.55 - pulse * 0.35})`
    ctx.lineWidth = 1.4 / scale
    ctx.stroke()
  }

  ctx.beginPath()
  ctx.arc(x, y, r, 0, Math.PI * 2)
  if (n.kind === 'asset') {
    ctx.fillStyle = COLORS.ground
    ctx.fill()
    ctx.lineWidth = opts.hot || opts.selected ? 2.4 : 1.7
    ctx.strokeStyle = n.degree === 0 ? COLORS.iceDim : COLORS.ice
    ctx.stroke()
    if (n.degree === 0) {
      ctx.beginPath()
      ctx.setLineDash([2.5 / scale, 2.5 / scale])
      ctx.arc(x, y, r + 5 / scale, 0, Math.PI * 2)
      ctx.strokeStyle = 'rgba(240,244,248,0.28)'
      ctx.lineWidth = 1 / scale
      ctx.stroke()
      ctx.setLineDash([])
    } else {
      // orbit tick marks — product hub feels “instrumented”
      ctx.strokeStyle = 'rgba(52,209,191,0.45)'
      ctx.lineWidth = 1.2 / scale
      for (let i = 0; i < 4; i++) {
        const a = (Math.PI / 2) * i + opts.now / 2800
        ctx.beginPath()
        ctx.arc(x, y, r + 5.5 / scale, a - 0.2, a + 0.2)
        ctx.stroke()
      }
    }
  } else if (n.kind === 'item') {
    ctx.fillStyle = ITEM_COLOR[n.itemKind ?? ''] ?? COLORS.ice
    ctx.shadowColor = ctx.fillStyle
    ctx.shadowBlur = 8
    ctx.fill()
    ctx.shadowBlur = 0
  } else {
    ctx.fillStyle = n.kev ? COLORS.red : n.likelihood === null ? COLORS.navy : likelihoodColor(Math.max(n.likelihood, 0.18))
    ctx.shadowColor = n.kev ? COLORS.red : COLORS.teal
    ctx.shadowBlur = opts.selected ? 18 : 10
    ctx.fill()
    ctx.shadowBlur = 0
    if (opts.selected) {
      ctx.lineWidth = 2.4 / scale
      ctx.strokeStyle = COLORS.ice
      ctx.beginPath()
      ctx.arc(x, y, r + 4 / scale, 0, Math.PI * 2)
      ctx.stroke()
    }
  }

  const showLabel =
    n.kind === 'asset' || opts.selected || opts.hot || (n.kind === 'story' && (opts.sparse || scale > 1.25))
  if (showLabel) {
    const size = (n.kind === 'asset' ? 12.5 : 10.5) / scale
    ctx.font = `${n.kind === 'asset' ? 650 : 550} ${size}px "Geist Variable", system-ui, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'top'
    ctx.fillStyle = n.kind === 'asset' ? COLORS.ice : opts.selected || opts.hot ? COLORS.ice : 'rgba(240,244,248,0.9)'
    ctx.shadowColor = 'rgba(7,17,29,0.9)'
    ctx.shadowBlur = 6
    const text = n.kind === 'story' && scale < 1.5 && n.label.length > 18 ? n.label.slice(0, 14) + '…' : n.label
    ctx.fillText(text, x, y + r + 5 / scale)
    ctx.shadowBlur = 0
  }
  ctx.restore()
}
