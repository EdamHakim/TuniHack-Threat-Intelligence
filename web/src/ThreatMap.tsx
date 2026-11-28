import { useEffect, useMemo, useRef, useState } from 'react'
import ForceGraph2D, { type ForceGraphMethods, type NodeObject } from 'react-force-graph-2d'
import type { GraphResponse, StorySummary } from './api'
import { fill } from './format'
import { useT } from './i18n'

type N = {
  id: string
  kind: 'asset' | 'story' | 'item'
  label: string
  score: number | null
  likelihood: number | null
  kev: boolean
  itemKind?: string
}
type L = { source: string; target: string }
type Node = NodeObject<N>

type Props = {
  graph: GraphResponse
  rows: StorySummary[] // the day's ranking, for each story's likelihood
  selected: string | null
  onSelect: (id: string) => void
}

const COLORS = { ice: '#f0f4f8', teal: '#34d1bf', navy: '#1b3a5a', amber: '#f5b84a', red: '#ff6b6b', line: 'rgba(240,244,248,0.12)' }
const ITEM_COLOR: Record<string, string> = { advisory: COLORS.teal, poc: COLORS.amber, kev: COLORS.red }
const still = matchMedia('(prefers-reduced-motion: reduce)').matches

// likelihood 0 → brand navy, 1 → teal
function likelihoodColor(p: number) {
  const a = [0x1b, 0x3a, 0x5a]
  const b = [0x34, 0xd1, 0xbf]
  const c = a.map((v, i) => Math.round(v + (b[i] - v) * Math.min(1, Math.max(0, p))))
  return `rgb(${c.join(',')})`
}

export default function ThreatMap({ graph, rows, selected, onSelect }: Props) {
  const { t } = useT()
  const box = useRef<HTMLDivElement>(null)
  const fg = useRef<ForceGraphMethods<Node, L> | undefined>(undefined)
  const [size, setSize] = useState({ w: 600, h: 520 })
  const prev = useRef(new Map<string, Node>())
  const fitted = useRef(false)

  useEffect(() => {
    const el = box.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // keep every surviving node where it was, and drop new items next to their story, so a
  // Time Machine step animates as "snap in and drift" instead of a fresh layout
  const data = useMemo(() => {
    const like = new Map(rows.map((r) => [r.id, r.score.likelihood]))
    const parent = new Map(graph.edges.map((e) => [e.source, e.target]))
    const kev = new Set(graph.nodes.filter((n) => n.label.startsWith('kev:')).map((n) => parent.get(n.id)))
    const nodes: Node[] = graph.nodes.map((n) => {
      const old = prev.current.get(n.id)
      const anchor = old ?? prev.current.get(parent.get(n.id) ?? '')
      return {
        id: n.id,
        kind: n.kind,
        label: n.label,
        score: n.score,
        likelihood: like.get(n.id) ?? null,
        kev: kev.has(n.id),
        itemKind: n.kind === 'item' ? n.label.split(':')[0] : undefined,
        ...(anchor ? { x: anchor.x, y: anchor.y, vx: old?.vx ?? 0, vy: old?.vy ?? 0 } : {}),
      }
    })
    prev.current = new Map(nodes.map((n) => [n.id, n]))
    return { nodes, links: graph.edges.map((e) => ({ ...e })) }
  }, [graph, rows])

  useEffect(() => {
    // products repel hard so each one owns a neighbourhood; items hug their story
    fg.current?.d3Force('link')?.distance((l: { source: Node }) => (l.source.kind === 'item' ? 12 : 55))
    fg.current?.d3Force('charge')?.strength((n: Node) => (n.kind === 'asset' ? -900 : n.kind === 'story' ? -70 : -6))
  }, [])

  const stories = data.nodes.filter((n) => n.kind === 'story').length
  const assets = data.nodes.filter((n) => n.kind === 'asset').length

  return (
    <div className="map" ref={box}>
      <div role="img" aria-label={fill(t('map.aria'), { stories, assets })}>
        <ForceGraph2D<N, L>
          ref={fg}
          graphData={data}
          width={size.w}
          height={size.h}
          backgroundColor="rgba(0,0,0,0)"
          linkColor={() => COLORS.line}
          linkWidth={1}
          cooldownTicks={still ? 0 : 200}
          warmupTicks={still ? 120 : 0}
          enableNodeDrag={false}
          onEngineStop={() => {
            // frame the first layout only; later Time Machine steps keep the camera still
            if (fitted.current) return
            fitted.current = true
            fg.current?.zoomToFit(still ? 0 : 500, 40)
          }}
          nodeLabel={(n) => (n.kind === 'item' ? t(`kind.${n.itemKind}`, n.label) : n.label)}
          onNodeClick={(n) => n.kind === 'story' && onSelect(n.id)}
          nodeCanvasObject={(n, ctx, scale) => drawNode(n, ctx, scale, n.id === selected)}
          nodePointerAreaPaint={(n, color, ctx) => {
            ctx.fillStyle = color
            ctx.beginPath()
            ctx.arc(n.x ?? 0, n.y ?? 0, radius(n) + 2, 0, 2 * Math.PI)
            ctx.fill()
          }}
        />
      </div>
      <ul className="small muted pointer-events-none absolute bottom-3 left-3.5 m-0 flex list-none flex-wrap gap-x-3.5 gap-y-1 rounded-[14px] bg-[rgb(7_17_29/0.7)] px-3 py-2 backdrop-blur-[8px] [&>li]:inline-flex [&>li]:items-center [&>li]:gap-1.5" aria-hidden="true">
        <li><span className="inline-block size-[9px] rounded-[50%]" style={{ background: COLORS.teal }} />{t('map.likely')}</li>
        <li><span className="inline-block size-[9px] rounded-[50%]" style={{ background: COLORS.navy, outline: `1px solid ${COLORS.teal}` }} />{t('map.unlikely')}</li>
        <li><span className="inline-block size-[9px] rounded-[50%]" style={{ background: COLORS.red }} />{t('map.kev')}</li>
        <li><span className="inline-block size-[9px] rounded-[50%] border-[1.5px] border-ice bg-ground" />{t('map.asset')}</li>
      </ul>
    </div>
  )
}

function radius(n: Node) {
  if (n.kind === 'asset') return 9
  if (n.kind === 'item') return 2.2
  return 4 + Math.sqrt(Math.max(0, n.score ?? 0)) * 9
}

function drawNode(n: Node, ctx: CanvasRenderingContext2D, scale: number, isSelected: boolean) {
  const x = n.x ?? 0
  const y = n.y ?? 0
  const r = radius(n)
  ctx.beginPath()
  ctx.arc(x, y, r, 0, 2 * Math.PI)
  if (n.kind === 'asset') {
    ctx.fillStyle = '#07111d'
    ctx.fill()
    ctx.lineWidth = 1.5
    ctx.strokeStyle = COLORS.ice
    ctx.stroke()
  } else if (n.kind === 'item') {
    ctx.fillStyle = ITEM_COLOR[n.itemKind ?? ''] ?? COLORS.ice
    ctx.fill()
  } else {
    ctx.fillStyle = n.kev ? COLORS.red : n.likelihood === null ? COLORS.navy : likelihoodColor(n.likelihood)
    ctx.fill()
    if (isSelected) {
      ctx.lineWidth = 2 / scale
      ctx.strokeStyle = COLORS.ice
      ctx.beginPath()
      ctx.arc(x, y, r + 4 / scale, 0, 2 * Math.PI)
      ctx.stroke()
    }
  }
  // labels: products always, the selected story when zoomed out, every story when zoomed in
  if (n.kind === 'asset' || isSelected || (n.kind === 'story' && scale > 2.2)) {
    const size = (n.kind === 'asset' ? 12 : 10) / scale
    ctx.font = `${n.kind === 'asset' ? 600 : 450} ${size}px "Geist Variable", system-ui, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'top'
    ctx.fillStyle = n.kind === 'asset' ? COLORS.ice : 'rgba(240,244,248,0.8)'
    ctx.fillText(n.label, x, y + r + 3 / scale)
  }
}
