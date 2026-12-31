// Persistent macOS recognizer. Same private JSON/base64 pipe as local_voice.cjs.
#import <Foundation/Foundation.h>
#include <whisper.h>
#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>

static NSData *recognize(whisper_context *model, const std::string &line) {
    NSData *data = [NSData dataWithBytes:line.data() length:line.size()];
    NSArray *request = [NSJSONSerialization JSONObjectWithData:data options:0 error:nil];
    if (![request isKindOfClass:NSArray.class] || request.count != 2) return nil;
    if (request[1] == NSNull.null) return NSData.data; // warmup
    if (![request[0] isEqual:@"en"] || ![request[1] isKindOfClass:NSString.class]) return nil;
    NSData *audio = [[NSData alloc] initWithBase64EncodedString:request[1] options:0];
    if (!audio.length || audio.length > 960000 || audio.length % 2) return nil;
    std::vector<float> samples(audio.length / 2);
    const auto *pcm = static_cast<const int16_t *>(audio.bytes);
    for (size_t i = 0; i < samples.size(); ++i) samples[i] = pcm[i] / 32768.f;

    auto params = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    params.language = "en";
    params.no_context = true;
    params.initial_prompt = std::getenv("SUPPORT_PUBLIC_TITLES");
    params.carry_initial_prompt = true;
    params.no_timestamps = true;
    params.print_progress = params.print_realtime = params.print_timestamps = false;
    params.greedy.best_of = 1;
    params.temperature_inc = 0;
    if (whisper_full(model, params, samples.data(), (int)samples.size()) != 0) return nil;
    std::string transcript;
    for (int i = 0; i < whisper_full_n_segments(model); ++i)
        transcript += whisper_full_get_segment_text(model, i);
    return [NSData dataWithBytes:transcript.data() length:transcript.size()];
}

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    ggml_backend_load_all_from_path(BACKENDS);
    if (!ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU) ||
        !ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_GPU)) return 1;
    auto opts = whisper_context_default_params();
    opts.use_gpu = true;
    auto *model = whisper_init_from_file_with_params(argv[1], opts);
    if (!model) return 1;
    // Compile GPU kernels before a caller speaks. No audio is retained between requests.
    auto warm = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    warm.language = "en";
    warm.no_context = true;
    warm.no_timestamps = true;
    warm.temperature_inc = 0;
    std::vector<float> silence(16000);
    if (whisper_full(model, warm, silence.data(), (int)silence.size()) != 0) return 1;
    std::string line;
    while (std::getline(std::cin, line)) {
        @autoreleasepool {
            NSData *result = recognize(model, line);
            if (!result) break;
            std::cout << "ok:" << [result base64EncodedStringWithOptions:0].UTF8String << std::endl;
        }
    }
    whisper_free(model);
}
