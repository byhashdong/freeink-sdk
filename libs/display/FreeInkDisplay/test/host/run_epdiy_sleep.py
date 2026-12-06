#!/usr/bin/env python3
"""Exercise the production sleep cleanup with recording panel stubs."""
from pathlib import Path
import subprocess
import tempfile
s=(Path(__file__).resolve().parents[2]/"src/driver/EpdiyDriver.cpp").read_text()
a=s.index("enum class Draw")
b=s.index("}  // namespace",a)
c=s.index("void EpdiyDriver::deepSleep(")
d=s.index("void EpdiyDriver::display(",c)
e=s.index("void EpdiyDriver::copyGrayscaleLsb(",d)
code=r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <string>
using EpdWaveform=int;
static int g_hl,MY_WAVEFORM,fastWave;
static bool g_started=true,g_glassMatchesFront=true,g_resyncPending,g_deepInk,powerGood=true;
static bool g_sleepFrameClean=false,g_basePending,g_firstFrameAllPixels;
enum class RefreshMode {Full,Half,Fast};
static uint32_t expandFrame(const uint8_t*) {return 1;}
static std::string calls;
static const EpdWaveform* selected;
enum EpdDrawError {EPD_DRAW_SUCCESS=0, EPD_DRAW_EMPTY_LINE_QUEUE=1, FAILED=2};
static EpdDrawError clearError=EPD_DRAW_SUCCESS,drawError=EPD_DRAW_SUCCESS;
#define LOG_INF(tag, ...) ((void)std::printf(__VA_ARGS__))
#define LOG_ERR(...) ((void)0)
static constexpr int MODE_GC16=0;
static int64_t esp_timer_get_time(){return 0;}
static void epd_poweron(){calls+='+';}
static void epd_poweroff(){calls+='-';}
namespace metalioplus {bool panelPowerGood(){return powerGood;}}
static int epd_ambient_temperature(){return 25;}
static const EpdWaveform* my_waveform_fast(){return &fastWave;}
static void epd_hl_waveform(int*,const EpdWaveform* wave){selected=wave;}
static EpdDrawError epd_hl_update_screen_full(int*,int,int){calls+='D';return drawError;}
static EpdDrawError epd_hl_update_screen(int*,int,int){calls+='D';return drawError;}
static EpdDrawError epd_hl_update_screen_from_white(int*,int,int){assert(selected==&MY_WAVEFORM);calls+='R';return drawError;}
static EpdDrawError epd_clear_checked(){calls+='C';return clearError;}
static int epd_last_leading_skip(){return 0;}
struct EpdBus {};
static unsigned cancellations;
struct EpdiyDriver {void deepSleep(EpdBus&); void requestResync(uint8_t); void skipInitialResync(); void display(EpdBus&,const uint8_t*,const uint8_t*,RefreshMode,bool); void cancelGrayscale16() {++cancellations;}};
"""+s[a:b]+s[s.index("void EpdiyDriver::requestResync("):e]+r"""
int main(){
 EpdBus bus; EpdiyDriver driver;
 driver.deepSleep(bus);assert(calls=="+CR-" && g_glassMatchesFront);
 calls.clear();g_started=false;driver.deepSleep(bus);assert(calls.empty());
 calls.clear();g_started=true;g_glassMatchesFront=false;driver.deepSleep(bus);assert(calls.empty());
 calls.clear();g_glassMatchesFront=true;powerGood=false;driver.deepSleep(bus);
 assert(calls=="+-" && !g_glassMatchesFront);
 calls.clear();powerGood=true;g_glassMatchesFront=true;clearError=FAILED;driver.deepSleep(bus);
 assert(calls=="+C-" && !g_glassMatchesFront);
 calls.clear();g_glassMatchesFront=true;clearError=EPD_DRAW_SUCCESS;drawError=FAILED;driver.deepSleep(bus);
 assert(calls=="+CR-" && !g_glassMatchesFront);
 // Exercise the actual display -> drawFront -> sleep path.
 drawError=EPD_DRAW_SUCCESS;clearError=EPD_DRAW_SUCCESS;g_resyncPending=false;
 uint8_t fb=0;
 calls.clear();driver.display(bus,&fb,nullptr,RefreshMode::Full,true);
 assert(calls=="+CR-" && g_sleepFrameClean);
 unsigned before=cancellations;calls.clear();driver.deepSleep(bus);
 assert(calls.empty() && cancellations==before+1);
 driver.requestResync(1);calls.clear();driver.deepSleep(bus);
 assert(calls=="+CR-");g_resyncPending=false;
 for (auto mode : {RefreshMode::Fast,RefreshMode::Half}) {
  calls.clear();driver.display(bus,&fb,nullptr,mode,true);
  assert(calls=="+D-" && !g_sleepFrameClean);
  calls.clear();driver.deepSleep(bus);assert(calls=="+CR-");
 }
 // Even a grayscale draw using Clean cannot satisfy the plain-frame policy.
 drawFront(Draw::Clean);assert(!g_sleepFrameClean);
 calls.clear();driver.deepSleep(bus);assert(calls=="+CR-");
 driver.display(bus,&fb,nullptr,RefreshMode::Full,true);
 drawError=FAILED;driver.display(bus,&fb,nullptr,RefreshMode::Full,true);
 assert(!g_sleepFrameClean && !g_glassMatchesFront);
 calls.clear();driver.deepSleep(bus);assert(calls.empty());
 drawError=EPD_DRAW_SUCCESS;g_resyncPending=false;
 driver.display(bus,&fb,nullptr,RefreshMode::Full,true);
 powerGood=false;driver.display(bus,&fb,nullptr,RefreshMode::Full,true);
 assert(!g_sleepFrameClean && !g_glassMatchesFront);
 calls.clear();driver.deepSleep(bus);assert(calls.empty());
 puts("Sleep skips only a successful plain clean; other waveforms, failures and power faults retain safe handling");
}
"""
with tempfile.TemporaryDirectory(prefix="epdiy-sleep-") as tmp:
 p=Path(tmp);(p/"test.cpp").write_text(code)
 subprocess.run(["c++","-std=c++17","-Wall","-Wextra","-Werror","-fsanitize=address,undefined",str(p/"test.cpp"),"-o",str(p/"test")],check=True)
 subprocess.run([str(p/"test")],check=True)
