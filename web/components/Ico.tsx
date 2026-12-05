import {
  Activity,
  AlignLeft,
  Archive,
  ArrowRight,
  ArrowUp,
  BadgeCheck,
  Bot,
  BotOff,
  BookOpen,
  BookText,
  Braces,
  Check,
  Cloud,
  Code,
  Coins,
  Columns3,
  Container,
  Copy,
  Cpu,
  Download,
  FileArchive,
  FileCode,
  FileCode2,
  FilePlus2,
  Files,
  FileStack,
  FileText,
  FileType2,
  FlaskConical,
  Gauge,
  GitCompare,
  Globe,
  HardDrive,
  Image,
  KeyRound,
  Laptop,
  LayoutGrid,
  Layers,
  Link2,
  ListTree,
  Lock,
  Mail,
  MessageCircleQuestion,
  NotebookPen,
  Plug,
  Presentation,
  Route,
  ScanText,
  Scale,
  Search,
  Server,
  Sheet,
  ShieldCheck,
  Table,
  Tag,
  Terminal,
  Upload,
  UserRound,
  Users,
  Wrench,
  type LucideIcon,
} from "lucide-react";

/**
 * The site's one icon set: Lucide, drawn at a single stroke so every
 * mark reads as the same ink line as the board's cut edges. Named by
 * meaning, so data files can say `icon: "privacy"` and stay serialisable.
 */
const ICONS = {
  // site sections
  products: LayoutGrid,
  docs: BookText,
  pricing: Tag,
  benchmark: Gauge,
  // products
  core: Cpu,
  cloud: Cloud,
  dev: Braces,
  // ways in
  install: Download,
  cli: Terminal,
  python: FileCode2,
  http: Globe,
  mcp: Plug,
  docker: Container,
  curl: Terminal,
  typescript: FileCode,
  chunks: Layers,
  // ideas
  formats: Files,
  noLlm: BotOff,
  local: Laptop,
  flatText: AlignLeft,
  structure: ListTree,
  retrieval: Search,
  agents: Bot,
  evals: FlaskConical,
  archives: Archive,
  privacy: ShieldCheck,
  compare: GitCompare,
  scan: ScanText,
  addFormat: FilePlus2,
  link: Link2,
  tools: Wrench,
  team: Users,
  license: Scale,
  hosting: Server,
  question: MessageCircleQuestion,
  coverage: FileStack,
  pipeline: Route,
  key: KeyRound,
  beta: BadgeCheck,
  lock: Lock,
  // table rows
  who: UserRound,
  size: HardDrive,
  pages: FileText,
  cost: Coins,
  status: Activity,
  side: Columns3,
  // file kinds
  pdf: FileText,
  docx: FileType2,
  pptx: Presentation,
  xlsx: Sheet,
  html: Code,
  epub: BookOpen,
  csv: Table,
  json: Braces,
  ipynb: NotebookPen,
  eml: Mail,
  rtf: FileType2,
  zip: FileArchive,
  image: Image,
  code: FileCode,
  // actions
  upload: Upload,
  copy: Copy,
  check: Check,
  next: ArrowRight,
  up: ArrowUp,
} satisfies Record<string, LucideIcon>;

export type IconName = keyof typeof ICONS;

/** A leading mark for a label. Decorative: the text beside it carries the meaning. */
export default function Ico({ name, className }: { name: IconName; className?: string }) {
  const Glyph = ICONS[name];
  // A mark is decoration: a missing one must never take a page down.
  if (!Glyph) return null;
  return (
    <Glyph
      className={className ? `ico ${className}` : "ico"}
      aria-hidden="true"
      focusable="false"
      strokeWidth={2}
    />
  );
}
