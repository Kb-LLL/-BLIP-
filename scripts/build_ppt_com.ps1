$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$SlidesPath = Join-Path $Root "docs\slides.json"
$OutputName = $env:BLIP_PPT_NAME
if (-not $OutputName) {
    $OutputName = "blip-course-presentation.pptx"
}
$Output = Join-Path $Root $OutputName
$Encoding = [System.Text.Encoding]::UTF8
$SlideData = [System.IO.File]::ReadAllText($SlidesPath, $Encoding) | ConvertFrom-Json

$PowerPoint = $null
$Presentation = $null
try {
    $PowerPoint = New-Object -ComObject PowerPoint.Application
    $Presentation = $PowerPoint.Presentations.Add()

    $TitleSlide = $Presentation.Slides.Add(1, 1)
    $TitleSlide.Shapes.Title.TextFrame.TextRange.Text = $SlideData.cover.title
    $TitleSlide.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = $SlideData.cover.subtitle

    $Index = 2
    foreach ($Item in $SlideData.slides) {
        $Slide = $Presentation.Slides.Add($Index, 2)
        $Slide.Shapes.Title.TextFrame.TextRange.Text = $Item.title
        $Body = $Slide.Shapes.Placeholders.Item(2).TextFrame.TextRange
        $Body.Text = ($Item.bullets -join "`r")
        $Body.Font.Name = "Microsoft YaHei"
        $Body.Font.Size = 24
        $Slide.Shapes.Title.TextFrame.TextRange.Font.Name = "Microsoft YaHei"
        $Slide.Shapes.Title.TextFrame.TextRange.Font.Size = 30
        $Index++
    }

    $Presentation.SaveAs($Output, 24)
    Write-Output "Generated: $Output"
}
finally {
    if ($Presentation) { $Presentation.Close() }
    if ($PowerPoint) { $PowerPoint.Quit() }
}
