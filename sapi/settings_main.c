#include <windows.h>
#include <wchar.h>
#include "pitch_probe.h"

static int pitch_test(void)
{
    int de=PRIMARYLANGID(GetUserDefaultUILanguage())==LANG_GERMAN;
    HANDLE event=CreateEventW(NULL,TRUE,TRUE,RELOQ_PITCH_PROBE_EVENT);
    if(!event||GetLastError()==ERROR_ALREADY_EXISTS){
        if(event)CloseHandle(event);
        MessageBoxW(NULL,de?L"Der Test ist bereits aktiv oder konnte nicht gestartet werden.":
                 L"The test is already running or could not start.",L"ReLoq C",MB_ICONINFORMATION);
        return 1;
    }
    MessageBoxW(NULL,de?
        L"Der Tonh\u00f6hentest ist aktiv. Wechseln Sie mit Alt+Tab zur Anwendung.\n\n"
        L"ReLoq spricht vor jeder Gruppe die von SAPI angeforderte Tonh\u00f6hen\u00e4nderung. "
        L"Achten Sie darauf, vor welchen Worten sich die Zahl \u00e4ndert. "
        L"Der Test trennt die Gruppen und zeichnet nichts auf.\n\n"
        L"Zum Beenden kehren Sie zu diesem Fenster zur\u00fcck und dr\u00fccken Escape.":
        L"Pitch test active. Use Alt+Tab to switch to your application.\n\n"
        L"ReLoq announces the pitch adjustment requested by SAPI before each group. "
        L"Listen for the words following a different number. "
        L"The test separates the groups and records nothing.\n\n"
        L"Return to this window and press Escape to end the test.",
        de?L"ReLoq C - SAPI5-Tonh\u00f6hentest":L"ReLoq C - SAPI5 pitch test",MB_OK);
    ResetEvent(event);CloseHandle(event);
    return 0;
}

int WINAPI wWinMain(HINSTANCE instance,HINSTANCE previous,WCHAR *arguments,int show)
{
    (void)previous;(void)show;
    if(arguments&&!wcscmp(arguments,L"--pitch-test"))return pitch_test();
    WCHAR path[2048];
    DWORD n=GetModuleFileNameW(instance,path,2048);if(!n||n>=2048)return 1;
    WCHAR *p=wcsrchr(path,L'\\');if(!p||p-path>2000)return 1;wcscpy(p+1,L"ReLoqSapi.dll");
    HMODULE module=LoadLibraryExW(path,NULL,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
    if(!module){MessageBoxW(NULL,L"ReLoqSapi.dll could not be loaded.",L"ReLoq C",MB_ICONERROR);return 1;}
    FARPROC address=GetProcAddress(module,"ReLoqSettings");HRESULT (WINAPI *dialog)(HWND,int)=NULL;
    memcpy(&dialog,&address,sizeof address);HRESULT hr=dialog?dialog(NULL,-1):E_FAIL;
    FreeLibrary(module);return FAILED(hr)?1:0;
}
