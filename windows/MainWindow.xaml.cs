using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using System;
using System.Collections.Generic;
using System.Linq;
using System.ServiceProcess;
using System.Threading.Tasks;

namespace Relay;

public sealed record Entry(string Name, string Display, string State, string Startup, bool CanStop);

public sealed partial class MainWindow : Window
{
    private List<Entry> rows = new();
    private bool busy;
    private bool valid;

    public MainWindow()
    {
        InitializeComponent();
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1060, 740));
        Filter.Items.Add("All states");
        foreach (var state in Enum.GetNames<ServiceControllerStatus>()) Filter.Items.Add(state);
        Filter.SelectedIndex = 0;
        Search.TextChanged += (_, _) => Render();
        Filter.SelectionChanged += (_, _) => Render();
        Services.SelectionChanged += (_, _) => Controls();
        Refresh(this, new RoutedEventArgs());
    }

    private static List<Entry> Inventory()
    {
        var result = new List<Entry>();
        foreach (var service in ServiceController.GetServices())
        {
            using (service)
            {
                string startup;
                try { startup = service.StartType.ToString(); }
                catch (InvalidOperationException) { startup = "Unknown"; }
                catch (System.ComponentModel.Win32Exception) { startup = "Unknown"; }
                result.Add(new(service.ServiceName, service.DisplayName, service.Status.ToString(),
                               startup, service.CanStop));
            }
        }
        return result.OrderBy(s => s.Display).ToList();
    }

    private void Render()
    {
        var selected = (Services.SelectedItem as Entry)?.Name;
        var visible = rows.Where(s =>
            (Filter.SelectedIndex == 0 || s.State == Filter.SelectedItem as string) &&
            (s.Name + " " + s.Display).Contains(Search.Text, StringComparison.OrdinalIgnoreCase)).ToList();
        Services.ItemsSource = visible;
        Services.SelectedItem = visible.Find(s => s.Name == selected);
        Summary.Text = $"Total   {rows.Count}       Running   {rows.Count(s => s.State == "Running")}       Stopped   {rows.Count(s => s.State == "Stopped")}       Shown   {visible.Count}";
        Controls();
    }

    private void Controls()
    {
        var item = Services.SelectedItem as Entry;
        Reload.IsEnabled = !busy;
        StartButton.IsEnabled = valid && !busy && item?.State == "Stopped" && item.Startup != "Disabled";
        StopButton.IsEnabled = valid && !busy && item?.CanStop == true;
        RestartButton.IsEnabled = StopButton.IsEnabled && item?.Startup != "Disabled";
    }

    private async void Refresh(object sender, RoutedEventArgs args) => await Load();

    private async Task Load(Action? operation = null)
    {
        busy = true;
        valid = false;
        Controls();
        Notice.Text = "Working…";
        try
        {
            if (operation != null) await Task.Run(operation);
            rows = await Task.Run(Inventory);
            valid = true;
            Notice.Text = $"Updated {DateTime.Now:T}";
        }
        catch (Exception e)
        {
            Notice.Text = $"Refresh required • {e.Message} {e.InnerException?.Message}";
        }
        finally
        {
            busy = false;
            Render();
        }
    }

    private async void Change(object sender, RoutedEventArgs args)
    {
        if (Services.SelectedItem is not Entry item || busy) return;
        var action = (string)((Button)sender).Content;
        var dialog = new ContentDialog {
            XamlRoot = Root.XamlRoot, Title = $"{action} {item.Name}?",
            Content = "This can interrupt applications that use the service.",
            PrimaryButtonText = action, CloseButtonText = "Cancel",
            DefaultButton = ContentDialogButton.Close
        };
        if (await dialog.ShowAsync() != ContentDialogResult.Primary) return;
        await Load(() =>
        {
            using var service = new ServiceController(item.Name);
            var timeout = TimeSpan.FromSeconds(30);
            if (action is "Stop" or "Restart")
            {
                service.Stop(false);
                service.WaitForStatus(ServiceControllerStatus.Stopped, timeout);
            }
            if (action is "Start" or "Restart")
            {
                service.Start();
                service.WaitForStatus(ServiceControllerStatus.Running, timeout);
            }
        });
    }
}
