# JARVIS AGENT EYES: stays open and answers one request per line (base64 JSON in, base64 JSON out).
# It reads the names of the buttons, boxes and texts of ONE window with Windows UI Automation. It never takes pictures.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, WindowsBase
# Older style windows (Save dialogs, installers) only show their buttons when compiled code makes the first call.
try { Add-Type -ReferencedAssemblies UIAutomationClient, UIAutomationTypes, WindowsBase -TypeDefinition 'using System.Windows.Automation; public class JarvisWarm { public static void Up() { AutomationElement.RootElement.FindFirst(TreeScope.Children, Condition.TrueCondition); } }'
    [JarvisWarm]::Up() } catch { }
$AE = [Windows.Automation.AutomationElement]; $CT = [Windows.Automation.ControlType]
$kinds = @($CT::Button, $CT::Edit, $CT::Document, $CT::ListItem, $CT::Hyperlink, $CT::TreeItem, $CT::MenuItem, $CT::TabItem, $CT::CheckBox,
    $CT::RadioButton, $CT::ComboBox, $CT::SplitButton, $CT::DataItem, $CT::Slider, $CT::Text)
$any = New-Object Windows.Automation.OrCondition(@($kinds | ForEach-Object { New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, $_) }))
$cond = New-Object Windows.Automation.AndCondition(@($any, (New-Object Windows.Automation.PropertyCondition($AE::IsOffscreenProperty, $false))))
$cr = New-Object Windows.Automation.CacheRequest
foreach ($p in @($AE::NameProperty, $AE::ControlTypeProperty, $AE::BoundingRectangleProperty, $AE::IsEnabledProperty, $AE::IsPasswordProperty,
        $AE::AutomationIdProperty, $AE::HelpTextProperty, $AE::HasKeyboardFocusProperty, [Windows.Automation.TogglePattern]::ToggleStateProperty,
        [Windows.Automation.ValuePattern]::ValueProperty, [Windows.Automation.SelectionItemPattern]::IsSelectedProperty)) { $cr.Add($p) }
$script:els = @{}

function Cut($s, $n) { $s = [string]$s; if ($s.Length -gt $n) { $s.Substring(0, $n) } else { $s } }
function Kind($e) { $e.Cached.ControlType.ProgrammaticName.Replace('ControlType.', '') }
function Prop($e, $p) { $v = $e.GetCachedPropertyValue($p, $true); if ($v -eq $AE::NotSupported) { $null } else { $v } }

function Look($q) {
    $script:els = @{}; $items = New-Object Collections.ArrayList; $texts = New-Object Collections.ArrayList; $id = 0
    foreach ($h in $q.hwnds) {
        try { $root = $AE::FromHandle([IntPtr][long]$h) } catch { continue }
        $scope = $cr.Activate()
        try { $all = $root.FindAll([Windows.Automation.TreeScope]::Descendants, $cond) } finally { $scope.Dispose() }
        foreach ($e in $all) {
            try {
                $r = $e.Cached.BoundingRectangle; if ($r.IsEmpty -or $r.Width -le 1 -or $r.Height -le 1) { continue }
                $k = Kind $e; $n = [string]$e.Cached.Name
                if ($k -eq 'Text') { if ($n.Trim() -and $texts.Count -lt 90) { [void]$texts.Add((Cut $n 160)) }; continue }
                if (-not $n.Trim()) { $n = [string]$e.Cached.HelpText }
                if (-not $n.Trim() -and $k -notin 'Edit', 'Document', 'ComboBox') { $n = [string]$e.Cached.AutomationId; if (-not $n.Trim()) { continue } }
                if ($items.Count -ge 170) { continue }
                $pw = [bool]$e.Cached.IsPassword
                $o = @{ i = $id; t = $k; n = (Cut $n 120); x = [int]($r.X + $r.Width / 2); y = [int]($r.Y + $r.Height / 2); w = [int]$r.Width; h = [int]$r.Height; on = [bool]$e.Cached.IsEnabled; p = $pw; f = [bool]$e.Cached.HasKeyboardFocus }
                $tg = Prop $e ([Windows.Automation.TogglePattern]::ToggleStateProperty); if ($null -ne $tg) { $o.s = [string]$tg }
                $sel = Prop $e ([Windows.Automation.SelectionItemPattern]::IsSelectedProperty); if ($sel) { $o.sel = $true }
                if (-not $pw) { $v = Prop $e ([Windows.Automation.ValuePattern]::ValueProperty); if ($v) { $o.v = (Cut $v 300); $o.vl = ([string]$v).Length } }
                $script:els[$id] = @{ e = $e; n = [string]$e.Cached.Name; k = $k }
                [void]$items.Add($o); $id++
            } catch { }
        }
    }
    $canvas = $null
    if ($q.canvas) { try { $w = $AE::FromHandle([IntPtr][long]$q.hwnds[0])
        $c = $w.FindFirst([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.AndCondition((New-Object Windows.Automation.PropertyCondition($AE::ControlTypeProperty, $CT::Group)), (New-Object Windows.Automation.PropertyCondition($AE::AutomationIdProperty, 'image')))))
        if ($c) { $r = $c.Current.BoundingRectangle; $canvas = @([int]$r.X, [int]$r.Y, [int]($r.X + $r.Width), [int]($r.Y + $r.Height)) } } catch { } }
    @{ ok = $true; items = $items; texts = $texts; canvas = $canvas }
}

function Pattern($e, $p) { $o = $null; if ($e.TryGetCurrentPattern($p, [ref]$o)) { $o } else { $null } }

function Act($q) {
    $m = $script:els[[int]$q.id]; if (-not $m) { return @{ ok = $false; why = 'gone' } }
    $e = $m.e
    # the thing must still be the same thing: same name, same kind, still visible
    try { $c = $e.Current; if ($c.Name -ne $m.n -or $c.ControlType.ProgrammaticName -ne ('ControlType.' + $m.k) -or $c.IsOffscreen) { return @{ ok = $false; why = 'changed' } } }
    catch { return @{ ok = $false; why = 'gone' } }
    if (-not $c.IsEnabled) { return @{ ok = $false; why = 'disabled' } }
    if ($q.how -eq 'focus') { if ($c.IsPassword) { return @{ ok = $false; why = 'password' } }; $e.SetFocus(); return @{ ok = $true; how = 'focus'; has = [bool]$e.Current.HasKeyboardFocus } }
    if ($q.how -eq 'value') { $v = Pattern $e ([Windows.Automation.ValuePattern]::Pattern); $s = ''; if ($v) { $s = [string]$v.Current.Value }
        if (-not $s) { $t = Pattern $e ([Windows.Automation.TextPattern]::Pattern); if ($t) { $s = $t.DocumentRange.GetText(4000) } }; return @{ ok = $true; v = $s } }
    if ($q.how -eq 'press') {
        $p = Pattern $e ([Windows.Automation.InvokePattern]::Pattern); if ($p) { $p.Invoke(); return @{ ok = $true; how = 'invoke' } }
        $p = Pattern $e ([Windows.Automation.TogglePattern]::Pattern); if ($p) { $p.Toggle(); return @{ ok = $true; how = 'toggle' } }
        $p = Pattern $e ([Windows.Automation.SelectionItemPattern]::Pattern); if ($p -and -not $p.Current.IsSelected) { $p.Select(); return @{ ok = $true; how = 'select' } }
        $p = Pattern $e ([Windows.Automation.ExpandCollapsePattern]::Pattern); if ($p) { if ($p.Current.ExpandCollapseState -eq 'Expanded') { $p.Collapse() } else { $p.Expand() }; return @{ ok = $true; how = 'expand' } }
    }
    $r = $c.BoundingRectangle
    @{ ok = $true; how = 'mouse'; x = [int]($r.X + $r.Width / 2); y = [int]($r.Y + $r.Height / 2) }
}

# TALK_PATCH: one named button, also when it must be scrolled to (WhatsApp settings)
function Named($q) {
    foreach ($h in $q.hwnds) {
        try { $root = $AE::FromHandle([IntPtr][long]$h); $all = $root.FindAll([Windows.Automation.TreeScope]::Descendants, $any) } catch { continue }
        foreach ($e in $all) { try { $n = [string]$e.Current.Name; if ((Kind2 $e) -ne 'Text' -and $n -match $q.name -and $e.Current.IsEnabled) {
            if ($q.press) { foreach ($p in [Windows.Automation.InvokePattern]::Pattern, [Windows.Automation.SelectionItemPattern]::Pattern, [Windows.Automation.TogglePattern]::Pattern, [Windows.Automation.ExpandCollapsePattern]::Pattern) {
                $o = Pattern $e $p; if ($o) { if ($o.Invoke) { $o.Invoke() } elseif ($o.Select) { $o.Select() } elseif ($o.Toggle) { $o.Toggle() } else { $o.Expand() }; return @{ ok = $true; n = (Cut $n 120) } } }; continue }
            return @{ ok = $true; n = (Cut $n 120) } } } catch { } }
    }
    @{ ok = $false; why = 'not found' }
}
function Kind2($e) { $e.Current.ControlType.ProgrammaticName.Replace('ControlType.', '') }

while ($null -ne ($line = [Console]::In.ReadLine())) {
    try {
        $q = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($line)) | ConvertFrom-Json
        $answer = switch ($q.op) { 'named' { Named $q } 'at' { $e = $AE::FromPoint((New-Object Windows.Point($q.x, $q.y))); $c = $e.Current; @{ ok = $true; n = (Cut $c.Name 120); t = $c.ControlType.ProgrammaticName.Replace('ControlType.', '') } } 'look' { Look $q } 'act' { Act $q } default { @{ ok = $true } } }
    } catch { $answer = @{ ok = $false; why = 'error'; msg = (Cut $_.Exception.Message 200) } }
    [Console]::Out.WriteLine([Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($answer | ConvertTo-Json -Compress -Depth 5))))
    [Console]::Out.Flush()
}
