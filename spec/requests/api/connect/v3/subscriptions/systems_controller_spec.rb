require 'rails_helper'

RSpec.describe Api::Connect::V3::Subscriptions::SystemsController do
  describe '#announce' do
    include_context 'version header', 3
    include_context 'profile sets'
    let(:url) { connect_systems_url(format: :json) }
    let(:headers) { { 'Content-Type' => 'application/json; charset=utf-8' }.merge(version_header) }

    context 'when there are no additional parameters' do
      before { post url }
      subject { response }

      it { is_expected.to be_successful }

      it 'sets last_seen_at, so that purge can remove the system later' do
        expect(System.last.last_seen_at).to be_within(1.minute).of(Time.zone.now)
      end

      describe 'JSON response' do
        subject { json_response }

        its([:login]) { is_expected.to start_with 'SCC_' }
        its(:keys) { is_expected.to include :password }
      end
    end

    context 'when there are additional parameters' do
      before { post url, params: { payload: { hostname: 'testhost' } }.to_json, headers: headers }
      subject { response }

      it { is_expected.to be_successful }
      its(:status) { is_expected.to eq 201 }

      describe 'JSON response' do
        subject { json_response }

        its([:login]) { is_expected.to start_with 'SCC_' }
        its(:keys) { is_expected.to include :password }
      end
    end

    context 'when multiple systems are announced' do
      before do
        System.delete_all # to remove excessive systems created by factories

        3.times do |i|
          post url, params: { hostname: "testhost#{i}" }.to_json, headers: headers
        end
      end

      subject { System }

      its(:count) { is_expected.to eq(3) }

      describe 'hostnames' do
        subject { System.pluck(:hostname) }

        it { is_expected.to match_array(%w[testhost0 testhost1 testhost2]) }
      end
    end

    context 'with hwinfo parameters' do
      let(:hwinfo_parameter) do
        {
          cpus: 8,
          sockets: 1,
          arch: 'x86_64',
          hypervisor: 'XEN',
          uuid: 'f46906c5-d87d-4e4c-894b-851e80376003',
          cloud_provider: 'cloud'
        }
      end

      it 'stores the hwinfo parameters as system information' do
        post url, params: { hwinfo: hwinfo_parameter }.to_json, headers: headers

        expect(response).to be_successful
        expect(response).to have_http_status(:created)

        system = System.find_by(login: json_response[:login])

        expect(system.system_information).to eq(hwinfo_parameter.to_json)
      end
    end

    context 'with system_profiles parameters' do
      it 'stores the supplied profiles via the linked table' do
        post url, params: { system_profiles: profile_set_all }.to_json, headers: headers

        expect(response).to be_successful
        expect(response).to have_http_status(:created)
        expect(response.headers['X-System-Profiles-Action']).not_to be_present

        system = System.find_by(login: json_response[:login])

        expect(
          system.profiles.each_with_object({}) do |profile, hash|
            hash.merge!(profile.as_payload)
          end.symbolize_keys
        ).to match(profile_set_all)
      end

      it 'handles incomplete profiles correctly setting header to clear-cache' do
        post url, params: { system_profiles: profile_set_a1_no_data }.to_json, headers: headers

        expect(response).to be_successful
        expect(response).to have_http_status(:created)
        expect(response.headers['X-System-Profiles-Action']).to be_present
        expect(response.headers['X-System-Profiles-Action']).to eq('clear-cache')

        system = System.find_by(login: json_response[:login])

        expect(system.system_profiles.count).to eq(0)
        expect(system.profiles.count).to eq(0)
      end

      it 'handles invalid profiles correctly setting header to clear-cache' do
        post url, params: { system_profiles: profile_set_a1_no_ident }.to_json, headers: headers

        expect(response).to be_successful
        expect(response).to have_http_status(:created)
        expect(response.headers['X-System-Profiles-Action']).to be_present
        expect(response.headers['X-System-Profiles-Action']).to eq('clear-cache')

        system = System.find_by(login: json_response[:login])

        expect(system.system_profiles.count).to eq(0)
        expect(system.profiles.count).to eq(0)
      end

      it 'handles mixed profiles correctly setting header to clear-cache' do
        post url, params: { system_profiles: profile_set_mixed }.to_json, headers: headers

        expect(response).to be_successful
        expect(response).to have_http_status(:created)
        expect(response.headers['X-System-Profiles-Action']).to be_present
        expect(response.headers['X-System-Profiles-Action']).to eq('clear-cache')

        system = System.find_by(login: json_response[:login])

        expect(
          system.profiles.each_with_object({}) do |profile, hash|
            hash.merge!(profile.as_payload)
          end.symbolize_keys
        ).to match(profile_set_mixed_complete)
      end
    end

    context 'with system_profiles parameters and a profile creation error' do
      before do
        allow(Profile).to receive(:ensure_profile_exists).and_raise(StandardError.new('DB Error'))
      end

      it 'creates system but fails profile update, setting header to clear-cache' do
        post url, params: { system_profiles: profile_set_all, hostname: 'testhost' }.to_json, headers: headers

        expect(response).to be_successful
        expect(response).to have_http_status(:created)
        expect(response.headers['X-System-Profiles-Action']).to eq('clear-cache')

        system = System.find_by(login: json_response[:login])

        expect(system.profiles.count).to eq(0)
      end
    end

    context 'with system_profiles parameters and a profile creation error on retry' do
      before do
        allow(Profile).to receive(:ensure_profile_exists).and_raise(StandardError.new('DB Error'))
        allow(System).to receive(:create!).and_raise(StandardError.new('Another DB Error'))
      end

      it 're-raises when system creation fails' do
        expect do
          post url, params: { system_profiles: profile_set_all, hostname: 'testhost' }.to_json, headers: headers
        end.to raise_error(StandardError, 'Another DB Error')
      end
    end

    context 'with system_profiles parameters and a creation error when no profiles are present' do
      before do
        allow(System).to receive(:create!).and_raise(StandardError.new('Unique constraint violation'))
      end

      it 're-raises the error when no profiles were present' do
        expect do
          post url, params: { hostname: 'testhost' }.to_json, headers: headers
        end.to raise_error(StandardError, 'Unique constraint violation')
      end
    end
  end
end
