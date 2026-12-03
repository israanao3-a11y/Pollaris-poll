import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  GitCompare,
  Lock,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import api, { extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import BipolarSpectrum from '../components/BipolarSpectrum';
import BrandLogo from '../components/ui/BrandLogo';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import Loader from '../components/ui/Loader';

export default function LandingPage() {
  const { isAuthenticated } = useAuth();
  const [stats, setStats] = useState(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState(null);
  const [demoValue, setDemoValue] = useState(65);

  useEffect(() => {
    let active = true;
    api
      .get('/stats/public')
      .then((res) => {
        if (active) setStats(res.data);
      })
      .catch((err) => {
        if (active) setStatsError(extractErrorMessage(err));
      })
      .finally(() => {
        if (active) setStatsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const prodUsers = stats?.production ? stats.users ?? 0 : 0;
  const prodSurveys = stats?.production?.surveys ?? 0;
  const prodVotes = stats?.production?.votes ?? 0;
  const demoSurveys = stats?.demo?.surveys ?? 0;
  const demoVotes = stats?.demo?.votes ?? 0;

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-border-subtle bg-midnight/80 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <Link to="/" aria-label="Accueil POLARIS">
            <BrandLogo />
          </Link>

          <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-ink-muted">
            <a href="#accueil" className="text-white hover:text-violet-soft transition-colors">
              Accueil
            </a>
            <Link to="/explore" className="hover:text-white transition-colors">
              Explorer
            </Link>
            <a href="#a-propos" className="hover:text-white transition-colors">
              À propos
            </a>
          </nav>

          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <Link to="/dashboard">
                <Button size="sm">Tableau de bord</Button>
              </Link>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="ghost" size="sm">
                    Se connecter
                  </Button>
                </Link>
                <Link to="/register">
                  <Button size="sm">S&apos;inscrire</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section id="accueil" className="relative overflow-hidden py-16 lg:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            {/* Hero Left */}
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-violet-500/15 border border-violet-400/30 text-xs font-semibold text-violet-soft">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Sondage bipolaire continu</span>
              </div>

              <h1
                className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-[1.1] text-white"
                style={{ fontFamily: 'var(--font-display)' }}
              >
                Beyond Opinions.
                <span className="block bg-gradient-to-r from-violet-400 via-indigo-400 to-cyan-400 bg-clip-text text-transparent mt-1">
                  Discover Perspectives.
                </span>
              </h1>

              <p className="text-lg sm:text-xl text-ink-muted max-w-2xl leading-relaxed">
                Une plateforme intelligente pour sonder, analyser et comprendre les opinions.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <Link to={isAuthenticated ? '/create' : '/register'}>
                  <Button size="lg">Commencer</Button>
                </Link>
                <Link to="/explore">
                  <Button variant="secondary" size="lg">
                    Explorer les sondages
                    <ArrowRight className="w-4 h-4" />
                  </Button>
                </Link>
              </div>
            </div>

            {/* Hero Right: Glowing Sphere + Star + Orbital Ring (SVG/CSS only) */}
            <div className="lg:col-span-5 flex items-center justify-center overflow-hidden py-4">
              <div className="hero-float relative w-72 h-72 sm:w-80 sm:h-80 flex items-center justify-center">
                {/* Breathing luminous halo behind the sphere */}
                <div
                  aria-hidden="true"
                  className="hero-halo-breathe absolute inset-0 rounded-full bg-gradient-to-tr from-violet-600/30 via-indigo-500/20 to-blue-500/30 blur-3xl"
                />
                <svg
                  viewBox="0 0 320 320"
                  className="relative w-full h-full overflow-visible drop-shadow-[0_0_40px_rgba(124,58,237,0.45)]"
                  aria-hidden="true"
                >
                  <defs>
                    <radialGradient id="heroSphere" cx="40%" cy="35%" r="65%">
                      <stop offset="0%" stopColor="#6366F1" stopOpacity="0.6" />
                      <stop offset="55%" stopColor="#312E81" stopOpacity="0.5" />
                      <stop offset="100%" stopColor="#070B18" stopOpacity="0.95" />
                    </radialGradient>
                    <linearGradient id="heroOrbit" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#38BDF8" stopOpacity="0.9" />
                      <stop offset="50%" stopColor="#8B5CF6" stopOpacity="0.8" />
                      <stop offset="100%" stopColor="#3B82F6" stopOpacity="0.2" />
                    </linearGradient>
                    <linearGradient id="heroStar" x1="80" y1="80" x2="240" y2="240" gradientUnits="userSpaceOnUse">
                      <stop offset="0%" stopColor="#E0E7FF" />
                      <stop offset="45%" stopColor="#A78BFA" />
                      <stop offset="100%" stopColor="#38BDF8" />
                    </linearGradient>
                    <linearGradient id="heroShootingGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                      <stop offset="0%" stopColor="#38BDF8" stopOpacity="0" />
                      <stop offset="70%" stopColor="#A78BFA" stopOpacity="0.7" />
                      <stop offset="100%" stopColor="#FFFFFF" stopOpacity="1" />
                    </linearGradient>
                  </defs>

                  {/* Subtle twinkling background stars & rare shooting star */}
                  <g>
                    <circle cx="34" cy="54" r="1.4" fill="#E0E7FF" className="hero-bg-star" style={{ animationDelay: '0s' }} />
                    <circle cx="278" cy="48" r="1.2" fill="#38BDF8" className="hero-bg-star" style={{ animationDelay: '1.1s' }} />
                    <circle cx="294" cy="242" r="1.5" fill="#A78BFA" className="hero-bg-star" style={{ animationDelay: '2.3s' }} />
                    <circle cx="42" cy="268" r="1.2" fill="#E0E7FF" className="hero-bg-star" style={{ animationDelay: '0.6s' }} />
                    <circle cx="116" cy="24" r="1" fill="#38BDF8" className="hero-bg-star" style={{ animationDelay: '3.1s' }} />
                    <circle cx="218" cy="292" r="1.3" fill="#A78BFA" className="hero-bg-star" style={{ animationDelay: '1.8s' }} />

                    {/* Rare shooting star (12s loop) */}
                    <g transform="translate(56 42) rotate(26)">
                      <rect
                        x="0"
                        y="0"
                        width="44"
                        height="1.6"
                        rx="0.8"
                        fill="url(#heroShootingGrad)"
                        className="hero-shooting-star"
                      />
                    </g>
                  </g>

                  {/* Dark sphere */}
                  <circle
                    cx="160"
                    cy="160"
                    r="108"
                    fill="url(#heroSphere)"
                    stroke="rgba(167,139,250,0.35)"
                    strokeWidth="1.5"
                  />

                  {/* Tilted orbital plane: scaleY(0.3586) maps a r=145 circle onto rx=145, ry=52 */}
                  <g transform="translate(160 160) rotate(-24)">
                    <g transform="scale(1 0.3586)">
                      {/* Rotating orbital ring */}
                      <circle
                        cx="0"
                        cy="0"
                        r="145"
                        fill="none"
                        stroke="url(#heroOrbit)"
                        strokeWidth="4.2"
                        className="hero-orbit-ring-spin"
                      />
                      {/* Blue luminous satellite (32s/turn) */}
                      <g className="hero-orbit-dot-blue">
                        <circle cx="145" cy="0" r="6" fill="#38BDF8" />
                      </g>
                      {/* Violet luminous satellite (39s/turn, offset) */}
                      <g className="hero-orbit-dot-violet">
                        <circle cx="145" cy="0" r="5" fill="#A855F7" />
                      </g>
                    </g>
                  </g>

                  {/* Central 4-point star: slow rotation + gentle scale pulse */}
                  <g className="hero-star-rotate">
                    <g className="hero-star-pulse">
                      <path
                        d="M160 74L177 143L246 160L177 177L160 246L143 177L74 160L143 143L160 74Z"
                        fill="url(#heroStar)"
                      />
                    </g>
                  </g>

                  {/* Twinkling central white point */}
                  <circle cx="160" cy="160" r="8" fill="#FFFFFF" className="hero-core-twinkle" />
                </svg>
              </div>
            </div>
          </div>

          {/* Bottom Stats Row from GET /api/stats/public */}
          <div className="mt-14">
            <Card padding="p-6">
              {statsLoading ? (
                <Loader label="Chargement des statistiques de la plateforme..." className="py-4" />
              ) : statsError ? (
                <p className="text-sm text-rose-400 text-center">{statsError}</p>
              ) : (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 text-center divide-y sm:divide-y-0 sm:divide-x divide-border-subtle">
                    <div className="pt-2 sm:pt-0">
                      <p className="text-3xl font-extrabold text-white">{prodUsers}</p>
                      <p className="text-sm text-ink-muted mt-1">Utilisateurs</p>
                    </div>
                    <div className="pt-4 sm:pt-0">
                      <p className="text-3xl font-extrabold text-white">{prodSurveys}</p>
                      <p className="text-sm text-ink-muted mt-1">Sondages</p>
                    </div>
                    <div className="pt-4 sm:pt-0">
                      <p className="text-3xl font-extrabold text-white">{prodVotes}</p>
                      <p className="text-sm text-ink-muted mt-1">Votes</p>
                    </div>
                  </div>
                  {(demoSurveys > 0 || demoVotes > 0) && (
                    <p className="text-xs text-center text-ink-subtle pt-2 border-t border-border-subtle">
                      Données de démonstration comptées séparément : {demoSurveys} sondage(s) démo et{' '}
                      {demoVotes} vote(s) démo.
                    </p>
                  )}
                </div>
              )}
            </Card>
          </div>
        </div>
      </section>

      {/* Interactive BipolarSpectrum Demonstration */}
      <section className="py-12">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
          <Card className="border-violet-glow/30">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-6">
              <div>
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-500/15 text-blue-300 border border-blue-400/30 mb-2">
                  Démonstration interactive
                </span>
                <h2 className="text-xl font-bold text-white">
                  Testez l&apos;échelle bipolaire continue (0 à 100)
                </h2>
              </div>
              <span className="text-xs text-ink-muted">
                Exemple d&apos;aperçu — aucune donnée enregistrée
              </span>
            </div>

            <BipolarSpectrum
              leftLabel="Télétravail"
              rightLabel="Présentiel"
              min={0}
              max={100}
              value={demoValue}
              onChange={setDemoValue}
              mode="preview"
            />
          </Card>
        </div>
      </section>

      {/* Features & How It Works */}
      <section id="a-propos" className="py-16 border-t border-border-subtle">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-16">
          <div>
            <div className="text-center max-w-2xl mx-auto mb-12">
              <h2 className="text-3xl font-bold text-white">
                Conçu pour dépasser le simple « pour ou contre »
              </h2>
              <p className="mt-3 text-ink-muted">
                POLARIS capture la nuance sur un spectre continu et transforme les réponses en indicateurs mesurables.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              {[
                {
                  icon: SlidersHorizontal,
                  title: 'Spectre bipolaire 0–100',
                  desc: 'Mesurez l’intensité d’une opinion entre deux pôles opposés avec justification optionnelle.',
                },
                {
                  icon: BarChart3,
                  title: 'Consensus & Polarisation',
                  desc: 'Score de consensus normalisé et indicateur statistique de bimodalité à partir de 30 réponses.',
                },
                {
                  icon: GitCompare,
                  title: "Bataille d'opinions & Vagues",
                  desc: "Comparez les arguments de chaque camp et suivez l'évolution d'une vague à l'autre.",
                },
                {
                  icon: ShieldCheck,
                  title: 'Mode aveugle & Anonymat',
                  desc: 'Protégez les votes avec des jetons hachés et masquez les résultats jusqu’à la clôture.',
                },
              ].map((feat) => {
                const Icon = feat.icon;
                return (
                  <Card key={feat.title} hover>
                    <div className="w-10 h-10 rounded-xl bg-violet-500/20 border border-violet-400/30 flex items-center justify-center text-violet-300 mb-4">
                      <Icon className="w-5 h-5" />
                    </div>
                    <h3 className="text-base font-semibold text-white">{feat.title}</h3>
                    <p className="mt-2 text-sm text-ink-muted leading-relaxed">{feat.desc}</p>
                  </Card>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {[
              {
                step: '01',
                icon: CheckCircle2,
                title: 'Créez votre sondage',
                desc: 'Combinez questions bipolaires, QCM, Oui/Non, classements et réponses libres en 5 étapes.',
              },
              {
                step: '02',
                icon: Lock,
                title: 'Collectez des votes fiables',
                desc: 'Participez de façon authentifiée ou anonyme sans doublon grâce à la validation serveur.',
              },
              {
                step: '03',
                icon: BarChart3,
                title: 'Exportez le Passeport PDF',
                desc: 'Obtenez un rapport synthétique prêt pour la prise de décision avec graphiques intégrés.',
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <Card key={item.step}>
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-xs font-bold tracking-widest text-violet-soft">
                      ÉTAPE {item.step}
                    </span>
                    <Icon className="w-4 h-4 text-blue-400" />
                  </div>
                  <h3 className="text-base font-semibold text-white">{item.title}</h3>
                  <p className="mt-2 text-sm text-ink-muted">{item.desc}</p>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      <footer className="mt-auto border-t border-border-subtle py-6 text-center text-xs text-ink-subtle">
        POLARIS — Plateforme de sondage bipolaire et d&apos;analyse de perspectives
      </footer>
    </div>
  );
}
