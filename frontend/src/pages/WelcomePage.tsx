import { ApiStatus } from '../components/ApiStatus'

export function WelcomePage() {
  return (
    <main className="welcome">
      <h1>Welcome to Skillverse</h1>
      <p className="welcome__tagline">
        Discover and browse AI agents and skills published in public GitHub repositories.
      </p>
      <ApiStatus />
    </main>
  )
}
