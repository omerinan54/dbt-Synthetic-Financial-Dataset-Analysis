param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,

    [string]$Dataset = "raw_paysim",
    [string]$Table = "transactions",
    [string]$Location = "EU",
    [string]$GcsBucket = ""
)

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$SchemaPath = Join-Path $PSScriptRoot "raw_transactions_schema.json"
$SourceCsv = Join-Path $RootDir "PS_20174392719_1491204439457_log.csv"
$GzipPath = Join-Path $RootDir "data\PS_20174392719_1491204439457_log.csv.gz"
$ChunksDir = Join-Path $RootDir "data\chunks"

Write-Host "1) BigQuery dataset kontrol ediliyor: ${ProjectId}:${Dataset} (${Location})"
$prevEAP = $ErrorActionPreference
$ErrorActionPreference = "Continue"
bq --project_id="$ProjectId" show --dataset "${ProjectId}:${Dataset}" *> $null
$datasetExists = ($LASTEXITCODE -eq 0)
$ErrorActionPreference = $prevEAP

if (-not $datasetExists) {
    bq --project_id="$ProjectId" mk --dataset --location="$Location" "${ProjectId}:${Dataset}"
    if ($LASTEXITCODE -ne 0) { throw "BigQuery dataset oluşturulamadı." }
}
else {
    Write-Host "Dataset zaten mevcut, devam ediliyor..."
}

$TargetTable = "${ProjectId}:${Dataset}.${Table}"

if ($GcsBucket -ne "") {
    Write-Host "2) Gzip hazırlanıyor ve GCS'ye yükleniyor..."
    if (-not (Test-Path $GzipPath)) {
        python (Join-Path $PSScriptRoot "prepare_csv_for_bq.py") --mode gzip --input "$SourceCsv"
        if ($LASTEXITCODE -ne 0) { throw "Gzip hazırlama başarısız." }
    }

    $GcsUri = "gs://${GcsBucket}/paysim/PS_20174392719_1491204439457_log.csv.gz"
    gcloud storage cp "$GzipPath" "$GcsUri"
    if ($LASTEXITCODE -ne 0) { throw "GCS yüklemesi başarısız." }

    Write-Host "3) GCS üzerinden BigQuery'ye yükleniyor -> $TargetTable"
    bq --project_id="$ProjectId" --location="$Location" load `
        --source_format=CSV `
        --skip_leading_rows=1 `
        --replace `
        "$TargetTable" `
        "$GcsUri" `
        "$SchemaPath"
    if ($LASTEXITCODE -ne 0) { throw "BigQuery load başarısız." }
}
else {
    Write-Host "2) GCS bucket belirtilmedi; lokal parçalı yükleme (Sandbox uyumlu) hazırlanıyor..."
    python (Join-Path $PSScriptRoot "prepare_csv_for_bq.py") --mode split --input "$SourceCsv" --max-mb 80
    if ($LASTEXITCODE -ne 0) { throw "CSV bölme başarısız." }

    $Chunks = Get-ChildItem -Path $ChunksDir -Filter "paysim_part_*.csv" | Sort-Object Name
    $Index = 0
    foreach ($Chunk in $Chunks) {
        $Index++
        Write-Host "3.${Index}) Yükleniyor: $($Chunk.Name) -> $TargetTable"
        if ($Index -eq 1) {
            bq --project_id="$ProjectId" --location="$Location" load `
                --source_format=CSV `
                --skip_leading_rows=1 `
                --replace `
                "$TargetTable" `
                "$($Chunk.FullName)" `
                "$SchemaPath"
        }
        else {
            bq --project_id="$ProjectId" --location="$Location" load `
                --source_format=CSV `
                --skip_leading_rows=1 `
                --noreplace `
                "$TargetTable" `
                "$($Chunk.FullName)" `
                "$SchemaPath"
        }
        if ($LASTEXITCODE -ne 0) { throw "Parça yüklemesi başarısız: $($Chunk.Name)" }
    }
}

Write-Host "Tamamlandı! Satır sayısını doğrulamak için:"
Write-Host "  bq query --use_legacy_sql=false `"SELECT COUNT(*) AS row_cnt FROM ``${ProjectId}.${Dataset}.${Table}`` `""
