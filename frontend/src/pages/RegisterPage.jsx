import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { extractErrorMessage } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import BrandLogo from '../components/ui/BrandLogo';
import Button from '../components/ui/Button';
import Card from '../components/ui/Card';
import Input from '../components/ui/Input';

const MIN_USERNAME_LEN = 3;
const MIN_PASSWORD_LEN = 8;

export default function RegisterPage() {
  const { register } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();

  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (username.trim().length < MIN_USERNAME_LEN) {
      setError(`Le nom d'utilisateur doit contenir au moins ${MIN_USERNAME_LEN} caractères.`);
      return;
    }
    if (!email.includes('@')) {
      setError('Veuillez saisir une adresse e-mail valide.');
      return;
    }
    if (password.length < MIN_PASSWORD_LEN) {
      setError(`Le mot de passe doit contenir au moins ${MIN_PASSWORD_LEN} caractères.`);
      return;
    }

    setSubmitting(true);
    try {
      await register(username.trim(), email.trim(), password);
      addToast('Compte créé avec succès !', 'success');
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, "Impossible de créer le compte."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="flex items-center justify-between">
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-sm text-ink-muted hover:text-white transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            Retour à l&apos;accueil
          </Link>
          <BrandLogo size="sm" />
        </div>

        <Card>
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-white">Créer un compte</h1>
            <p className="mt-1 text-sm text-ink-muted">
              Rejoignez POLARIS pour lancer vos premiers sondages bipolaires.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="mb-4 rounded-xl bg-rose-500/15 border border-rose-500/40 px-4 py-3 text-sm text-rose-200"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <Input
              label="Nom d'utilisateur"
              type="text"
              name="username"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Votre nom"
              required
            />
            <Input
              label="Adresse e-mail"
              type="email"
              name="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="vous@exemple.com"
              required
            />
            <Input
              label="Mot de passe (8 caractères min.)"
              type="password"
              name="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
            <Button type="submit" loading={submitting} className="w-full mt-2">
              S&apos;inscrire
            </Button>
          </form>

          <p className="mt-6 text-center text-sm text-ink-muted">
            Déjà inscrit ?{' '}
            <Link to="/login" className="text-violet-soft hover:text-white font-medium">
              Se connecter
            </Link>
          </p>
        </Card>
      </div>
    </div>
  );
}
