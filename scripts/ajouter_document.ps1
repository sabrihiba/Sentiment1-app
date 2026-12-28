# Ajoute, remplace ou retire un document du corpus de sentiment-app.
# L'API gere l'index RAG; fonctionne aussi avec l'application Docker.
param(
    [string]$Fichier,
    [string]$Retirer,
    [switch]$Remplacer,
    [string]$Question,
    [string]$ApiUrl = 'http://localhost:8002',
    [string]$AdminKey = $env:RAG_ADMIN_KEY
)

$ErrorActionPreference = 'Stop'
if (([bool]$Fichier) -eq ([bool]$Retirer)) {
    throw 'Indiquez soit -Fichier, soit -Retirer.'
}
if (-not $AdminKey) {
    $AdminKey = Read-Host 'Cle administrateur (role admin dans API_KEYS de .env)'
}
if (-not $AdminKey) {
    throw 'Une cle administrateur est necessaire.'
}

$api = $ApiUrl.TrimEnd('/')
$headers = @{ 'X-API-Key' = $AdminKey }
if ($Fichier) {
    $source = (Resolve-Path -LiteralPath $Fichier -ErrorAction Stop).Path
    $nom = [IO.Path]::GetFileName($source)
    if ([IO.Path]::GetExtension($nom).ToLowerInvariant() -ne '.md') {
        throw 'Le document doit etre un fichier .md.'
    }
    $contenu = [IO.File]::ReadAllText($source, [Text.UTF8Encoding]::new($false))
    $corps = @{ fichier = $nom; contenu = $contenu; remplacer = [bool]$Remplacer } |
        ConvertTo-Json -Compress
    $resultat = Invoke-RestMethod -Method Post -Uri "$api/v1/rag/documents" `
        -Headers $headers -ContentType 'application/json; charset=utf-8' -Body $corps
    Write-Host "$($resultat.fichier) dans le corpus ; $($resultat.total) passages indexes."
} else {
    $nom = [IO.Path]::GetFileName($Retirer)
    if ($nom -ne $Retirer) {
        throw 'Indiquez seulement le nom du document a retirer.'
    }
    $nomEncode = [Uri]::EscapeDataString($nom)
    $resultat = Invoke-RestMethod -Method Delete -Uri "$api/v1/rag/documents/$nomEncode" `
        -Headers $headers
    Write-Host "$($resultat.fichier) retire ; $($resultat.total) passages indexes."
}

if ($Question) {
    $corps = @{ question = $Question } | ConvertTo-Json -Compress
    $reponse = Invoke-RestMethod -Method Post -Uri "$api/v1/rag/ask" `
        -ContentType 'application/json; charset=utf-8' -Body $corps -TimeoutSec 300
    Write-Host $reponse.answer.reponse
    foreach ($citation in $reponse.answer.citations) {
        Write-Host "  $($citation.source) : $($citation.section)"
    }
}
