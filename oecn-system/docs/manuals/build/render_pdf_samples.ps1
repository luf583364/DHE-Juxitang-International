# Render a few generated PDF pages with the Windows PDF runtime for visual review.
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType=WindowsRuntime]
$null = [Windows.Data.Pdf.PdfPageRenderOptions, Windows.Data.Pdf, ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$methods = [System.WindowsRuntimeSystemExtensions].GetMethods()
$resultMethod = $methods | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$actionMethod = $methods | Where-Object { $_.Name -eq 'AsTask' -and -not $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | Select-Object -First 1
function Wait-Result($operation, $type) {
    $task = $resultMethod.MakeGenericMethod($type).Invoke($null,@($operation))
    $task.Wait()
    return $task.Result
}
function Wait-Action($operation) {
    $task = $actionMethod.Invoke($null,@($operation))
    $task.Wait()
}
$manualRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$examples = @(@('01-用户操作手册.pdf',0,'pdf-user-cover.png'),@('01-用户操作手册.pdf',4,'pdf-user-steps.png'),@('02-管理员操作手册.pdf',4,'pdf-admin-review.png'),@('03-销售操作手册.pdf',7,'pdf-sales-contract.png'))
foreach ($sample in $examples) {
    $sourceFile = Wait-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync((Join-Path $manualRoot $sample[0]))) ([Windows.Storage.StorageFile])
    $pdfDoc = Wait-Result ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($sourceFile)) ([Windows.Data.Pdf.PdfDocument])
    $pdfPage = $pdfDoc.GetPage([uint32]$sample[1])
    $renderStream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
    $options = [Windows.Data.Pdf.PdfPageRenderOptions]::new()
    $options.DestinationWidth = 1100
    Wait-Action ($pdfPage.RenderToStreamAsync($renderStream,$options))
    $renderStream.Seek(0)
    $readStream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($renderStream)
    $target = Join-Path $PSScriptRoot $sample[2]
    $fileStream = [IO.File]::Open($target,[IO.FileMode]::Create)
    $readStream.CopyTo($fileStream)
    $fileStream.Dispose()
    $readStream.Dispose()
    $pdfPage.Dispose()
    Write-Output $target
}