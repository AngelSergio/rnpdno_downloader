param(
  [string]$InputXlsx,
  [string]$OutputXlsm
)

$ErrorActionPreference = 'Stop'

$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false

function Add-Label {
  param($container, [string]$name, [string]$caption, [double]$left, [double]$top, [double]$width = 140)
  $c = $container.Controls.Add('Forms.Label.1', $name, $true)
  $c.Caption = $caption
  $c.Left = $left
  $c.Top = $top
  $c.Width = $width
  $c.Height = 14
  $c
}

function Add-Text {
  param($container, [string]$name, [double]$left, [double]$top, [double]$width = 240)
  $c = $container.Controls.Add('Forms.TextBox.1', $name, $true)
  $c.Left = $left
  $c.Top = $top
  $c.Width = $width
  $c.Height = 18
  $c.Locked = $true
  $c
}

try {
  $wb = $excel.Workbooks.Open($InputXlsx)

  # Save as macro-enabled workbook.
  $xlOpenXMLWorkbookMacroEnabled = 52
  $wb.SaveAs($OutputXlsm, $xlOpenXMLWorkbookMacroEnabled)

  $vbproj = $wb.VBProject
  if (-not $vbproj) {
    throw "No se pudo acceder a VBProject. Verifica 'Confiar en el acceso al modelo de objetos de proyectos VBA'."
  }

  foreach ($name in @('modRNPDNOForm', 'frmRNPDNO')) {
    try {
      $comp = $vbproj.VBComponents.Item($name)
      if ($comp) { $vbproj.VBComponents.Remove($comp) }
    } catch {}
  }

  $mod = $vbproj.VBComponents.Add(1)
  $mod.Name = 'modRNPDNOForm'
  $modCode = @'
Option Explicit

Public Sub AbrirFormularioRNPDNO()
    frmRNPDNO.Show
End Sub
'@
  $mod.CodeModule.AddFromString($modCode)

  $uf = $vbproj.VBComponents.Add(3)
  $uf.Name = 'frmRNPDNO'
  $designer = $uf.Designer
  $designer.Caption = 'Consulta RNPDNO - Aguascalientes'

  Add-Label $designer 'lblSel' 'ID victima directa:' 12 12 120 | Out-Null
  $cmb = $designer.Controls.Add('Forms.ComboBox.1', 'cmbIdVictima', $true)
  $cmb.Left = 132; $cmb.Top = 10; $cmb.Width = 290; $cmb.Height = 20

  $btnRef = $designer.Controls.Add('Forms.CommandButton.1', 'btnRecargar', $true)
  $btnRef.Left = 430; $btnRef.Top = 9; $btnRef.Width = 95; $btnRef.Height = 22; $btnRef.Caption = 'Recargar IDs'

  $btnClose = $designer.Controls.Add('Forms.CommandButton.1', 'btnCerrar', $true)
  $btnClose.Left = 530; $btnClose.Top = 9; $btnClose.Width = 75; $btnClose.Height = 22; $btnClose.Caption = 'Cerrar'

  Add-Label $designer 'lblNom' 'Nombre completo' 12 44 110 | Out-Null
  Add-Text $designer 'txtNombre' 132 42 320 | Out-Null

  Add-Label $designer 'lblSexo' 'Sexo' 12 68 40 | Out-Null
  Add-Text $designer 'txtSexo' 132 66 80 | Out-Null

  Add-Label $designer 'lblEstat' 'Estatus' 230 68 55 | Out-Null
  Add-Text $designer 'txtEstatus' 288 66 260 | Out-Null

  Add-Label $designer 'lblEstado' 'Estado' 12 92 55 | Out-Null
  Add-Text $designer 'txtEstado' 132 90 150 | Out-Null

  Add-Label $designer 'lblMuni' 'Municipio' 300 92 65 | Out-Null
  Add-Text $designer 'txtMunicipio' 370 90 178 | Out-Null

  Add-Label $designer 'lblFH' 'Fecha hechos' 12 116 80 | Out-Null
  Add-Text $designer 'txtFechaHechos' 132 114 120 | Out-Null

  Add-Label $designer 'lblFP' 'Fecha percato' 270 116 84 | Out-Null
  Add-Text $designer 'txtFechaPercato' 370 114 120 | Out-Null

  Add-Label $designer 'lblDep' 'Dependencia origen' 12 140 110 | Out-Null
  Add-Text $designer 'txtDependencia' 132 138 416 | Out-Null

  Add-Label $designer 'lblMime' 'Mime imagen' 12 164 80 | Out-Null
  Add-Text $designer 'txtImageMime' 132 162 200 | Out-Null

  Add-Label $designer 'lblPath' 'Ruta imagen' 12 188 80 | Out-Null
  Add-Text $designer 'txtImagePath' 132 186 416 | Out-Null

  Add-Label $designer 'lblImg' 'Imagen' 12 214 60 | Out-Null
  $img = $designer.Controls.Add('Forms.Image.1', 'imgFoto', $true)
  $img.Left = 12; $img.Top = 232; $img.Width = 240; $img.Height = 230
  $img.BorderStyle = 1
  $img.PictureSizeMode = 3

  Add-Label $designer 'lblB64' 'Base64' 264 214 60 | Out-Null
  $txtB64 = $designer.Controls.Add('Forms.TextBox.1', 'txtBase64', $true)
  $txtB64.Left = 264; $txtB64.Top = 232; $txtB64.Width = 284; $txtB64.Height = 230
  $txtB64.MultiLine = $true
  $txtB64.ScrollBars = 2
  $txtB64.WordWrap = $false
  $txtB64.Locked = $true

  Add-Label $designer 'lblL' 'Campos listing.* (completos)' 560 44 220 | Out-Null
  $lstL = $designer.Controls.Add('Forms.ListBox.1', 'lstListing', $true)
  $lstL.Left = 560; $lstL.Top = 60; $lstL.Width = 390; $lstL.Height = 190
  $lstL.ColumnCount = 2
  $lstL.ColumnWidths = '180 pt;200 pt'

  Add-Label $designer 'lblD' 'Campos detail.* (completos)' 560 260 220 | Out-Null
  $lstD = $designer.Controls.Add('Forms.ListBox.1', 'lstDetail', $true)
  $lstD.Left = 560; $lstD.Top = 276; $lstD.Width = 390; $lstD.Height = 186
  $lstD.ColumnCount = 2
  $lstD.ColumnWidths = '180 pt;200 pt'

  $code = @'
Option Explicit

Private mWs As Worksheet
Private mCol As Object
Private mListingKeys As Collection
Private mDetailKeys As Collection
Private mB64PartKeys As Collection
Private mLastTempImage As String

Private Sub UserForm_Initialize()
    Me.Width = 980
    Me.Height = 560

    Set mWs = ThisWorkbook.Worksheets("AGUASCALIENTES_EXPANDED")
    Set mCol = CreateObject("Scripting.Dictionary")
    Set mListingKeys = New Collection
    Set mDetailKeys = New Collection
    Set mB64PartKeys = New Collection

    BuildHeaderIndex
    BuildKeyCollections
    LoadIds
End Sub

Private Sub UserForm_Terminate()
    On Error Resume Next
    If Len(mLastTempImage) > 0 Then Kill mLastTempImage
End Sub

Private Sub BuildHeaderIndex()
    Dim lastCol As Long, c As Long, h As String
    lastCol = mWs.Cells(1, mWs.Columns.Count).End(xlToLeft).Column
    For c = 1 To lastCol
        h = CStr(mWs.Cells(1, c).Value)
        If Len(h) > 0 Then mCol(h) = c
    Next c
End Sub

Private Sub BuildKeyCollections()
    Dim lastCol As Long, c As Long, h As String
    lastCol = mWs.Cells(1, mWs.Columns.Count).End(xlToLeft).Column
    For c = 1 To lastCol
        h = CStr(mWs.Cells(1, c).Value)
        If Left$(h, 8) = "listing." Then mListingKeys.Add h
        If Left$(h, 7) = "detail." Then mDetailKeys.Add h
        If Left$(h, 17) = "image_base64_part_" Then mB64PartKeys.Add h
    Next c
End Sub

Private Function ColIx(ByVal keyName As String) As Long
    If mCol.Exists(keyName) Then
        ColIx = CLng(mCol(keyName))
    Else
        ColIx = 0
    End If
End Function

Private Function V(ByVal rowNum As Long, ByVal keyName As String) As String
    Dim ix As Long
    ix = ColIx(keyName)
    If ix = 0 Or rowNum <= 0 Then Exit Function
    V = CStr(mWs.Cells(rowNum, ix).Value)
End Function

Private Sub LoadIds()
    Dim ix As Long, lastRow As Long, r As Long, v As String
    Dim seen As Object
    Set seen = CreateObject("Scripting.Dictionary")

    ix = ColIx("id_victima_directa")
    If ix = 0 Then Exit Sub

    cmbIdVictima.Clear
    lastRow = mWs.Cells(mWs.Rows.Count, ix).End(xlUp).Row
    For r = 2 To lastRow
        v = Trim$(CStr(mWs.Cells(r, ix).Value))
        If Len(v) > 0 Then
            If Not seen.Exists(v) Then
                seen(v) = True
                cmbIdVictima.AddItem v
            End If
        End If
    Next r
End Sub

Private Function FindRowById(ByVal idv As String) As Long
    Dim ix As Long, f As Range
    ix = ColIx("id_victima_directa")
    If ix = 0 Or Len(idv) = 0 Then Exit Function

    Set f = mWs.Columns(ix).Find(What:=idv, LookIn:=xlValues, LookAt:=xlWhole, MatchCase:=False)
    If Not f Is Nothing Then FindRowById = f.Row
End Function

Private Sub FillList(ByVal rowNum As Long, ByVal keys As Collection, ByVal lst As MSForms.ListBox, ByVal prefixLen As Long)
    Dim i As Long, k As String, itemValue As String, displayValue As String
    lst.Clear
    lst.RowSource = ""
    lst.ColumnCount = 2
    For i = 1 To keys.Count
        k = CStr(keys(i))
        itemValue = V(rowNum, k)
        displayValue = Replace(itemValue, vbCrLf, " ")
        displayValue = Replace(displayValue, vbLf, " ")
        If Len(displayValue) > 900 Then
            displayValue = Left$(displayValue, 900) & " ...[truncado]"
        End If
        lst.AddItem Mid$(k, prefixLen + 1)
        lst.List(lst.ListCount - 1, 1) = displayValue
    Next i
End Sub

Private Function MimeExt(ByVal mimeType As String, ByVal b64 As String) As String
    Dim m As String, sig As String
    m = LCase$(mimeType)
    sig = Left$(Trim$(b64), 12)

    ' Detect by Base64 signature first (more reliable than API mime metadata).
    If Left$(sig, 4) = "/9j/" Then
        MimeExt = ".jpg"
        Exit Function
    End If
    If Left$(sig, 8) = "iVBORw0K" Then
        MimeExt = ".png"
        Exit Function
    End If
    If Left$(sig, 4) = "R0lG" Then
        MimeExt = ".gif"
        Exit Function
    End If
    If Left$(sig, 2) = "Qk" Then
        MimeExt = ".bmp"
        Exit Function
    End If

    ' Fallback by mime type
    If InStr(1, m, "png", vbTextCompare) > 0 Then
        MimeExt = ".png"
    ElseIf InStr(1, m, "jpeg", vbTextCompare) > 0 Or InStr(1, m, "jpg", vbTextCompare) > 0 Then
        MimeExt = ".jpg"
    ElseIf InStr(1, m, "gif", vbTextCompare) > 0 Then
        MimeExt = ".gif"
    ElseIf InStr(1, m, "bmp", vbTextCompare) > 0 Then
        MimeExt = ".bmp"
    Else
        MimeExt = ".bin"
    End If
End Function

Private Function DecodeBase64ToTempFile(ByVal mimeType As String, ByVal b64 As String) As String
    On Error GoTo EH
    Dim dom As Object, node As Object
    Dim bytes() As Byte
    Dim f As Integer, p As String

    Set dom = CreateObject("MSXML2.DOMDocument.6.0")
    Set node = dom.createElement("b64")
    node.DataType = "bin.base64"
    node.Text = b64
    bytes = node.nodeTypedValue

    p = Environ$("TEMP") & "\rnpdno_" & Format$(Now, "yyyymmdd_hhnnss") & "_" & CStr(Int(Rnd() * 100000)) & MimeExt(mimeType, b64)
    f = FreeFile
    Open p For Binary Access Write As #f
    Put #f, , bytes
    Close #f
    DecodeBase64ToTempFile = p
    Exit Function
EH:
    DecodeBase64ToTempFile = ""
End Function

Private Function BuildBase64FromChunks(ByVal rowNum As Long) As String
    Dim i As Long, k As String, partText As String
    Dim outText As String
    outText = ""
    For i = 1 To mB64PartKeys.Count
        k = CStr(mB64PartKeys(i))
        partText = V(rowNum, k)
        If Len(partText) > 0 Then outText = outText & partText
    Next i
    BuildBase64FromChunks = outText
End Function

Private Function FileExtBySignature(ByVal filePath As String) As String
    On Error GoTo EH
    Dim f As Integer
    Dim b(1 To 8) As Byte
    f = FreeFile
    Open filePath For Binary Access Read As #f
    Get #f, 1, b
    Close #f

    If b(1) = &HFF And b(2) = &HD8 Then
        FileExtBySignature = ".jpg"
    ElseIf b(1) = &H89 And b(2) = &H50 And b(3) = &H4E And b(4) = &H47 Then
        FileExtBySignature = ".png"
    ElseIf b(1) = &H47 And b(2) = &H49 And b(3) = &H46 Then
        FileExtBySignature = ".gif"
    ElseIf b(1) = &H42 And b(2) = &H4D Then
        FileExtBySignature = ".bmp"
    Else
        FileExtBySignature = ".bin"
    End If
    Exit Function
EH:
    On Error Resume Next
    Close #f
    FileExtBySignature = ".bin"
End Function

Private Function CopyFileToTempWithDetectedExt(ByVal filePath As String) As String
    On Error GoTo EH
    Dim ext As String, tmp As String
    ext = FileExtBySignature(filePath)
    tmp = Environ$("TEMP") & "\rnpdno_file_" & Format$(Now, "yyyymmdd_hhnnss") & "_" & CStr(Int(Rnd() * 100000)) & ext
    FileCopy filePath, tmp
    CopyFileToTempWithDetectedExt = tmp
    Exit Function
EH:
    CopyFileToTempWithDetectedExt = ""
End Function

Private Sub RenderImage(ByVal rowNum As Long)
    Dim mime As String, b64 As String, p As String, fullPath As String
    Dim tmpFromFile As String

    mime = V(rowNum, "image_mime_type")
    b64 = BuildBase64FromChunks(rowNum)
    If Len(b64) = 0 Then b64 = V(rowNum, "image_base64")
    b64 = Replace(Replace(b64, vbCr, ""), vbLf, "")
    p = V(rowNum, "image_file_path")

    txtImageMime.Value = mime
    txtImagePath.Value = p
    txtBase64.Value = b64

    On Error Resume Next
    Set imgFoto.Picture = Nothing
    imgFoto.PictureSizeMode = 3
    If Len(mLastTempImage) > 0 Then Kill mLastTempImage
    mLastTempImage = ""
    On Error GoTo 0

    If Len(b64) > 0 Then
        mLastTempImage = DecodeBase64ToTempFile(mime, b64)
        If Len(mLastTempImage) > 0 Then
            On Error Resume Next
            imgFoto.Picture = LoadPicture(mLastTempImage)
            If Err.Number = 0 Then
                On Error GoTo 0
                Exit Sub
            End If
            Err.Clear
            On Error GoTo 0
        End If
    End If

    If Len(p) > 0 Then
        fullPath = Replace(p, "/", Application.PathSeparator)
        If Dir(fullPath) = "" Then
            fullPath = ThisWorkbook.Path & Application.PathSeparator & fullPath
        End If
        If Dir(fullPath) <> "" Then
            On Error Resume Next
            imgFoto.Picture = LoadPicture(fullPath)
            If Err.Number = 0 Then
                On Error GoTo 0
                Exit Sub
            End If
            Err.Clear
            On Error GoTo 0

            tmpFromFile = CopyFileToTempWithDetectedExt(fullPath)
            If Len(tmpFromFile) > 0 Then
                On Error Resume Next
                imgFoto.Picture = LoadPicture(tmpFromFile)
                If Err.Number = 0 Then
                    If Len(mLastTempImage) > 0 Then Kill mLastTempImage
                    mLastTempImage = tmpFromFile
                End If
                On Error GoTo 0
            End If
        End If
    End If
End Sub

Private Sub FillForm(ByVal rowNum As Long)
    Dim nom As String, ap1 As String, ap2 As String
    nom = Trim$(V(rowNum, "nombre"))
    ap1 = Trim$(V(rowNum, "primer_apellido"))
    ap2 = Trim$(V(rowNum, "segundo_apellido"))

    txtNombre.Value = Trim$(nom & " " & ap1 & " " & ap2)
    txtSexo.Value = V(rowNum, "sexo")
    txtEstatus.Value = V(rowNum, "estatus_victima")
    txtEstado.Value = V(rowNum, "estado")
    txtMunicipio.Value = V(rowNum, "municipio")
    txtFechaHechos.Value = V(rowNum, "fecha_hechos")
    txtFechaPercato.Value = V(rowNum, "fecha_percato")
    txtDependencia.Value = V(rowNum, "dependencia_origen")

    FillList rowNum, mListingKeys, lstListing, 8
    FillList rowNum, mDetailKeys, lstDetail, 7
    RenderImage rowNum
End Sub

Private Sub cmbIdVictima_Change()
    Dim r As Long
    r = FindRowById(CStr(cmbIdVictima.Value))
    If r > 0 Then FillForm r
End Sub

Private Sub btnRecargar_Click()
    LoadIds
End Sub

Private Sub btnCerrar_Click()
    Unload Me
End Sub
'@
  $uf.CodeModule.AddFromString($code)

  $wb.Save()
  $wb.Close($true)
  $excel.Quit()
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($wb) | Out-Null
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($excel) | Out-Null
  Write-Output "OK: $OutputXlsm"
}
catch {
  try { if ($wb) { $wb.Close($false) } } catch {}
  try { $excel.Quit() } catch {}
  throw
}
