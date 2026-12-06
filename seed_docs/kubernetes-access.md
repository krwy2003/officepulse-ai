# Konfiguracja dostępu do wewnętrznego klastra Kubernetes

Ten dokument opisuje procedurę uzyskania i konfiguracji dostępu do wewnętrznego klastra Kubernetes (`prod-eu-central` oraz `staging-k8s`).

## Wymagania wstępne
1. Aktywne konto firmowe SSO oraz dostęp do firmowego VPN (WireGuard).
2. Zainstalowane narzędzia lokalne: `kubectl` (>= 1.30) oraz `kubelogin` (OIDC).

## Kroki konfiguracji
1. Połącz się z firmowym VPN za pomocą klienta WireGuard.
2. Pobierz plik `kubeconfig` z wewnętrznego portalu DevOps lub uruchom:
   `aws eks update-kubeconfig --region eu-central-1 --name internal-k8s-cluster`
3. Zweryfikuj kontekst i zaloguj się przez SSO:
   `kubectl config use-context internal-k8s-cluster`
   `kubectl get namespaces`
4. W przypadku błędu `Unauthorized` skontaktuj się z zespołem **DevOps / Platform** na kanale `#devops-help`.
